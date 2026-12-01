#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""项目知识库 · 结构聚合器（蒸馏第一步，纯本地、不访问平台）。

把两类原料聚合为 AI 蒸馏的中间件：
  1. 全量用例基线 .memory/case-baseline.json → 按模块树分组（用例清单/等级/标签统计）
  2. 各版本 <version>/requirements/*.md     → 需求来源清单（标题结构/需求ID/行数）
另汇总 terminology / ambiguity-decisions / generation-history 作为补充源。

产物（项目根 .memory/knowledge/，跨版本共享）：
  aggregate.json         聚合中间件（AI 蒸馏的输入，可重复重建）
  knowledge-index.json   模块索引骨架：模块 → 卡片文件名/状态(pending|distilled)/stale
  <模块卡片>.md           由 AI 按 references/KNOWLEDGE-BASE.md 模板蒸馏写入（本脚本不写卡片）

语义提炼（功能归纳/需求点摘要/业务规则/覆盖缺口）由 AI 完成，本脚本只做结构聚合。
卡片经用户审查确认后，用 --mark-distilled 标记，生成流程（Phase 2）才会加载参考。

用法:
  python knowledge_build.py [--project-id <id>] [--versions v2.3.6,v2.4.0]
  python knowledge_build.py --mark-distilled "<模块路径key>"   # 用户确认卡片后标记
  python knowledge_build.py --show                            # 打印索引概要

--project-id 缺省时取基线中唯一项目；多个项目必须显式指定。
模块路径 key = 逐层模块名以 / 连接（与基线 module 数组一致），根模块为 (根)。
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

KNOW_DIR_NAME = 'knowledge'
AGGREGATE_NAME = 'aggregate.json'
INDEX_NAME = 'knowledge-index.json'

# 需求ID识别模式（与 PARSING-RULES.md 保持一致）
REQ_ID_PATTERNS = [
    r'REQ[-_]?\d{3,}',
    r'F[-_]?\d+(?:\.\d+)*',
    r'US[-_]?\d{3,}',
    r'MOD_[A-Z]+_\d+',
    r'[A-Z]{2,}-\d+',
    r'需求\d+',
]
REQ_ID_RE = re.compile('|'.join(REQ_ID_PATTERNS))
HEADING_RE = re.compile(r'^#{1,6}\s+(.+?)\s*$', re.MULTILINE)


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def load_json(path, default=None):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except (ValueError, OSError) as e:
        print(f'warning: 读取 {path} 失败({e})，按空处理', file=sys.stderr)
        return default


def card_filename(module_key: str) -> str:
    """模块路径 key → 安全卡片文件名（中文保留，其余非法字符转 _）"""
    name = re.sub(r'[^\w\u4e00-\u9fff-]+', '_', module_key).strip('_')
    return (name or 'root') + '.md'


def pick_project(baseline: dict, project_id: str) -> str:
    projects = baseline.get('projects') or {}
    if project_id:
        if project_id not in projects:
            die(f'基线中不存在项目 {project_id}，可选: {", ".join(projects) or "（空）"}')
        return project_id
    if len(projects) == 1:
        return next(iter(projects))
    die(f'基线含 {len(projects)} 个项目，请用 --project-id 指定: {", ".join(projects) or "（空）"}')


def aggregate_modules(cases: list) -> dict:
    modules = {}
    for c in cases:
        key = '/'.join(c.get('module') or []) or '(根)'
        m = modules.setdefault(key, {'caseCount': 0, 'levels': {}, 'tags': {}, 'cases': []})
        m['caseCount'] += 1
        level = str(c.get('level') or '未标')
        m['levels'][level] = m['levels'].get(level, 0) + 1
        for t in c.get('tags') or []:
            m['tags'][t] = m['tags'].get(t, 0) + 1
        m['cases'].append({
            'caseId': c.get('caseId') or '',
            'title': c.get('title') or '',
            'level': c.get('level') or '',
        })
    return modules


def scan_requirement_sources(root: Path, versions_filter) -> list:
    """扫描项目根下所有含 requirements/ 的版本目录，提取结构信息（不做语义归纳）。"""
    sources = []
    for vdir in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith('.')):
        req_dir = vdir / 'requirements'
        if not req_dir.is_dir():
            continue
        if versions_filter and vdir.name not in versions_filter:
            continue
        for md in sorted(req_dir.glob('*.md')):
            try:
                text = md.read_text(encoding='utf-8-sig')
            except (ValueError, OSError) as e:
                print(f'warning: 读取 {md} 失败({e})，跳过', file=sys.stderr)
                continue
            sources.append({
                'version': vdir.name,
                'file': f'{vdir.name}/requirements/{md.name}',
                'lines': len(text.splitlines()),
                'headings': HEADING_RE.findall(text)[:80],
                'reqIds': sorted(set(REQ_ID_RE.findall(text))),
            })
    return sources


def build_index(know_dir: Path, modules: dict, sources: list, pulled_at: str) -> dict:
    old = load_json(know_dir / INDEX_NAME, {}) or {}
    old_modules = old.get('modules') or {}
    src_count = {}
    for s in sources:
        # 需求来源按标题/模块名粗关联不到模块时计到全局；卡片蒸馏时由 AI 自行归属
        src_count[s['version']] = src_count.get(s['version'], 0) + 1
    index_modules = {}
    for key, m in modules.items():
        prev = old_modules.get(key) or {}
        card = card_filename(key)
        card_exists = (know_dir / card).exists()
        status = prev.get('status') if card_exists else None
        distilled_at = prev.get('distilledAt') if card_exists else None
        stale = False
        if card_exists and distilled_at and pulled_at:
            try:
                stale = datetime.fromisoformat(pulled_at) > datetime.fromisoformat(distilled_at)
            except ValueError:
                stale = False
        index_modules[key] = {
            'cardFile': card,
            'caseCount': m['caseCount'],
            'levels': m['levels'],
            'status': status or 'pending',
            'distilledAt': distilled_at,
            'stale': stale,
        }
    return {
        'updatedAt': datetime.now().isoformat(timespec='seconds'),
        'baselinePulledAt': pulled_at,
        'requirementSourceCount': len(sources),
        'versions': sorted(src_count),
        'modules': index_modules,
    }


def show_index(know_dir: Path):
    index = load_json(know_dir / INDEX_NAME)
    if not index:
        die('尚无 knowledge-index.json，请先运行聚合（不带 --show/--mark-distilled）')
    mods = index.get('modules') or {}
    done = sum(1 for m in mods.values() if m.get('status') == 'distilled')
    stale = sum(1 for m in mods.values() if m.get('stale'))
    print(f'知识库索引: 模块 {len(mods)} | 已蒸馏 {done} | 待蒸馏 {len(mods) - done} | 过期 {stale}')
    print(f'基线拉取于 {index.get("baselinePulledAt")} | 需求来源 {index.get("requirementSourceCount")} 份 | 版本 {", ".join(index.get("versions") or []) or "无"}')
    for key, m in mods.items():
        flag = '过期' if m.get('stale') else m.get('status')
        print(f'  [{flag}] {key} | 用例 {m["caseCount"]} | 卡片 {m["cardFile"]}')


def mark_distilled(know_dir: Path, module_key: str):
    index = load_json(know_dir / INDEX_NAME)
    if not index:
        die('尚无 knowledge-index.json，请先运行聚合')
    entry = (index.get('modules') or {}).get(module_key)
    if not entry:
        die(f'索引中不存在模块「{module_key}」')
    card = know_dir / entry['cardFile']
    if not card.exists():
        die(f'卡片文件不存在: {card}（先按 KNOWLEDGE-BASE.md 模板蒸馏写入，再标记）')
    entry['status'] = 'distilled'
    entry['distilledAt'] = datetime.now().isoformat(timespec='seconds')
    entry['stale'] = False
    (know_dir / INDEX_NAME).write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'已标记蒸馏完成: {module_key} → {entry["cardFile"]}', file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description='项目知识库结构聚合（基线+需求来源 → 蒸馏中间件）')
    parser.add_argument('--project-id', help='平台项目 ID（基线含多项目时必填）')
    parser.add_argument('--versions', help='只聚合指定版本目录，逗号分隔（缺省全部）')
    parser.add_argument('--mark-distilled', metavar='MODULE_KEY', help='用户确认卡片后标记模块蒸馏完成')
    parser.add_argument('--show', action='store_true', help='打印知识库索引概要')
    args = parser.parse_args()

    root = Path.cwd()
    know_dir = root / '.memory' / KNOW_DIR_NAME

    if args.show:
        show_index(know_dir)
        return
    if args.mark_distilled:
        mark_distilled(know_dir, args.mark_distilled)
        return

    baseline = load_json(root / '.memory' / 'case-baseline.json')
    if not baseline:
        die('未找到 .memory/case-baseline.json，请先在项目根执行 ms_case_pull.py 拉取全量基线')
    project_id = pick_project(baseline, args.project_id)
    proj = baseline['projects'][project_id]
    cases = proj.get('cases') or []
    if not cases:
        die(f'项目 {project_id} 基线为空，无可聚合用例')

    versions_filter = set(v.strip() for v in args.versions.split(',') if v.strip()) if args.versions else None
    modules = aggregate_modules(cases)
    sources = scan_requirement_sources(root, versions_filter)

    know_dir.mkdir(parents=True, exist_ok=True)
    aggregate = {
        'projectId': project_id,
        'builtAt': datetime.now().isoformat(timespec='seconds'),
        'baselinePulledAt': proj.get('pulledAt'),
        'totalCases': len(cases),
        'modules': modules,
        'requirementSources': sources,
        'terminology': load_json(root / '.memory' / 'terminology.json', {}) or {},
        'ambiguityDecisions': load_json(root / '.memory' / 'ambiguity-decisions.json', {}) or {},
        'generationHistory': load_json(root / '.memory' / 'generation-history.json', {}) or {},
    }
    agg_file = know_dir / AGGREGATE_NAME
    agg_file.write_text(json.dumps(aggregate, ensure_ascii=False, indent=2), encoding='utf-8')

    index = build_index(know_dir, modules, sources, proj.get('pulledAt') or '')
    (know_dir / INDEX_NAME).write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')

    done = sum(1 for m in index['modules'].values() if m['status'] == 'distilled')
    stale = sum(1 for m in index['modules'].values() if m['stale'])
    print(f'聚合完成: 模块 {len(modules)} | 用例 {len(cases)} | 需求来源 {len(sources)} 份（版本 {", ".join(index["versions"]) or "无"}）', file=sys.stderr)
    print(f'卡片状态: 已蒸馏 {done} | 待蒸馏 {len(modules) - done} | 过期 {stale}', file=sys.stderr)
    print(f'聚合中间件: {agg_file}', file=sys.stderr)
    print(f'模块索引: {know_dir / INDEX_NAME}', file=sys.stderr)
    print('下一步: AI 按 references/KNOWLEDGE-BASE.md 逐模块蒸馏卡片，用户确认后 --mark-distilled', file=sys.stderr)
    print(agg_file.resolve().as_posix())


if __name__ == '__main__':
    main()