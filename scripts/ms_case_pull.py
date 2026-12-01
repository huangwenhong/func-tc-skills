#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""拉取指定项目的全部功能用例，作为增量对比的基线。

流程：
  1. 分页 POST /functional/case/page 拉全量用例列表
  2. 逐条 GET /functional/case/detail/{id} 取完整步骤/前置/备注/标签/等级
  3. 用 /functional/case/module/tree/{projectId} 把 moduleId 还原为逐层模块名
  4. 归一化为与 MS 导入格式同构 + caseId 的基线记录

产物：
  <version>/docs/tmp/baseline_<14位时间戳>.json        全量基线（含元信息）
  <version>/docs/tmp/baseline_index_<14位时间戳>.json  紧凑索引（模块路径→用例摘要）
  .memory/case-baseline.json                           项目经验（按 projectId 刷新）

基线记录字段：caseId / module / title / level(P0-P3) / precondition / steps / expected / remark / tags
与 xmind_to_ms.py、convert_format.py 输出同构，便于 AI 直接对比生成新增/修改。

用法:
  python ms_case_pull.py <projectId> --version <version>
  python ms_case_pull.py <projectId> --module 登录            # 只拉相关模块
  python ms_case_pull.py <projectId> --no-detail              # 仅列表（快速模式，无步骤）

依赖：python3、openssl（签名）。缺 .env 配置时报错退出。
"""

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

# Windows GBK 控制台兼容：✅/❌ 等字符无法编码时替换输出，避免 UnicodeEncodeError 中断
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors='replace')
    except (AttributeError, ValueError):
        pass

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path=None):
        if dotenv_path and os.path.exists(dotenv_path):
            with open(dotenv_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        k, v = line.split('=', 1)
                        os.environ[k.strip()] = v.strip().strip('"').strip("'")

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
# .env 优先取当前工作目录（项目根），未找到时回退到 skill 安装目录（向后兼容）
ENV_FILE = Path.cwd() / '.env'
if not ENV_FILE.exists():
    ENV_FILE = SKILL_DIR / '.env'
if ENV_FILE.exists():
    load_dotenv(ENV_FILE)

sys.path.insert(0, str(SCRIPT_DIR))
from case_fields import PREFIX_PC, PREFIX_RC, parse_tags, strip_num, strip_prefix  # noqa: E402

BASE_URL = os.environ.get('MEGA_BASE_URL', '').rstrip('/')
AK = os.environ.get('MEGA_ACCESS_KEY', '')
SK = os.environ.get('MEGA_SECRET_KEY', '')
ORG_ID = os.environ.get('MEGA_ORGANIZATION_ID', '100001')

PAGE_PATH = os.environ.get('MEGA_FUNCTIONAL_CASE_PAGE_PATH', '/functional/case/page')
DETAIL_PATH = os.environ.get('MEGA_FUNCTIONAL_CASE_DETAIL_PATH', '/functional/case/detail/{id}')
MODULE_TREE_PATH = os.environ.get('MEGA_FUNCTIONAL_MODULE_TREE_PATH', '/functional/case/module/tree/{projectId}')


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def check_env():
    missing = [k for k, v in (
        ('MEGA_BASE_URL', BASE_URL), ('MEGA_ACCESS_KEY', AK), ('MEGA_SECRET_KEY', SK)
    ) if not v or v.startswith('your_')]
    if missing:
        die(
            '⚠️ Mega API 未配置\n\n检测到 .env 中以下配置项为空或仍为占位符：\n  - '
            + '\n  - '.join(missing)
            + '\n\n请先编辑项目根目录下的 .env 文件，填写实际的 Mega 连接信息后再拉取基线。'
        )


def signature():
    plain = f"{AK}|{uuid.uuid4()}|{int(time.time() * 1000)}"
    p = subprocess.run([
        'openssl', 'enc', '-aes-128-cbc',
        '-K', SK.encode().hex(), '-iv', AK.encode().hex(),
        '-base64', '-A', '-nosalt'
    ], input=plain.encode(), capture_output=True, check=True)
    return p.stdout.decode().strip()


def request_json(method, path, body=None):
    import urllib.request
    import urllib.error
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode('utf-8')
    headers = {'Content-Type': 'application/json', 'accessKey': AK, 'signature': signature()}
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode('utf-8', errors='replace'))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode('utf-8', errors='replace'))
        except Exception:
            return {'code': e.code, 'message': str(e), 'data': None}


def get_module_tree(project_id):
    r = request_json('GET', MODULE_TREE_PATH.replace('{projectId}', project_id))
    return (r.get('data') or []) if isinstance(r, dict) else []


def build_module_path_map(tree):
    """moduleId → 逐层模块名数组（一个节点即一层，名称原样）。"""
    mapping = {}

    def walk(nodes, prefix):
        for n in nodes or []:
            path = prefix + [n.get('name', '')]
            mid = n.get('id')
            if mid is not None:
                mapping[str(mid)] = path
            walk(n.get('children'), path)

    walk(tree, [])
    return mapping


def get_case_detail(case_id):
    r = request_json('GET', DETAIL_PATH.replace('{id}', case_id))
    return r.get('data') if isinstance(r, dict) else None


def _module_of(src, module_map):
    mid = str(src.get('moduleId') or '')
    if mid in module_map:
        return module_map[mid]
    name = src.get('moduleName') or ''
    return [name] if name and name != 'root' else []


def normalize_case(src, module_map, with_steps=True):
    """把平台用例（列表项或详情）归一化为基线记录。"""
    steps, expected = [], []
    if with_steps:
        raw = src.get('steps')
        if isinstance(raw, str):
            try:
                raw = json.loads(raw or '[]')
            except ValueError:
                raw = []
        for s in raw or []:
            if isinstance(s, dict):
                steps.append(strip_num(s.get('desc') or ''))
                expected.append(strip_num(s.get('result') or ''))
    return {
        'caseId': str(src.get('id') or ''),
        'module': _module_of(src, module_map),
        'title': src.get('name') or '',
        'level': src.get('functionalPriority') or src.get('priority') or '',
        'precondition': strip_prefix(src.get('prerequisite'), PREFIX_PC),
        'steps': steps,
        'expected': expected,
        'remark': strip_prefix(src.get('remark') or src.get('description'), PREFIX_RC),
        'tags': parse_tags(src.get('tags')),
    }


def pull_all_cases(project_id, module_filter=None, no_detail=False):
    module_map = build_module_path_map(get_module_tree(project_id))
    all_items, page = [], 1
    while True:
        body = {'current': page, 'pageSize': 100, 'projectId': project_id, 'organizationId': ORG_ID}
        r = request_json('POST', PAGE_PATH, body)
        data = r.get('data') or {}
        items = data.get('list') or []
        if not items:
            break
        all_items.extend(items)
        total = data.get('total', 0)
        if total and len(all_items) >= total:
            break
        page += 1
    print(f'项目共有 {len(all_items)} 条用例（列表已拉取）', file=sys.stderr)

    records = []
    for i, item in enumerate(all_items, 1):
        mod = _module_of(item, module_map)
        if module_filter and not any(module_filter in m for m in mod):
            continue
        if no_detail:
            rec = normalize_case(item, module_map, with_steps=False)
        else:
            detail = get_case_detail(str(item.get('id') or ''))
            src = detail if isinstance(detail, dict) and detail else item
            rec = normalize_case(src, module_map, with_steps=True)
        records.append(rec)
        if not no_detail and i % 50 == 0:
            print(f'  已读取详情 {i}/{len(all_items)}', file=sys.stderr)
    return records


def build_index(records):
    modules = {}
    for r in records:
        key = '/'.join(r['module']) or '(根)'
        modules.setdefault(key, []).append({
            'caseId': r['caseId'], 'title': r['title'], 'level': r['level'],
        })
    return modules


def write_memory(project_id, records, pulled_at):
    mem_dir = Path.cwd() / '.memory'
    mem_dir.mkdir(exist_ok=True)
    mem_file = mem_dir / 'case-baseline.json'
    mem = {}
    if mem_file.exists():
        try:
            mem = json.loads(mem_file.read_text(encoding='utf-8'))
        except (ValueError, OSError):
            mem = {}
    if not isinstance(mem, dict):
        mem = {}
    mem.setdefault('projects', {})
    mem['projects'][project_id] = {
        'pulledAt': pulled_at, 'total': len(records), 'cases': records,
    }
    mem_file.write_text(json.dumps(mem, ensure_ascii=False, indent=2), encoding='utf-8')
    return mem_file


def main():
    parser = argparse.ArgumentParser(description='拉取指定项目全量功能用例作为增量对比基线')
    parser.add_argument('project_id', help='目标项目 ID')
    parser.add_argument('--version', help='版本目录名，产物写入 <version>/docs/tmp/')
    parser.add_argument('--module', help='只拉取模块名包含该关键字的用例')
    parser.add_argument('--no-detail', action='store_true', help='仅用列表字段（快速模式，无步骤/预期）')
    args = parser.parse_args()

    check_env()
    project_id = args.project_id
    records = pull_all_cases(project_id, args.module, args.no_detail)

    ts = datetime.now().strftime('%Y%m%d%H%M%S')
    pulled_at = datetime.now().isoformat(timespec='seconds')
    out_dir = Path.cwd() / (args.version or '') / 'docs' / 'tmp'
    out_dir.mkdir(parents=True, exist_ok=True)

    baseline_file = out_dir / f'baseline_{ts}.json'
    baseline_file.write_text(json.dumps({
        'projectId': project_id, 'pulledAt': pulled_at,
        'total': len(records), 'cases': records,
    }, ensure_ascii=False, indent=2), encoding='utf-8')

    index_file = out_dir / f'baseline_index_{ts}.json'
    index = build_index(records)
    index_file.write_text(json.dumps({
        'projectId': project_id, 'pulledAt': pulled_at,
        'total': len(records), 'modules': index,
    }, ensure_ascii=False, indent=2), encoding='utf-8')

    mem_file = write_memory(project_id, records, pulled_at)

    print(f'基线用例 {len(records)} 条 | 模块 {len(index)} 个', file=sys.stderr)
    print(f'全量基线: {baseline_file}', file=sys.stderr)
    print(f'紧凑索引: {index_file}', file=sys.stderr)
    print(f'项目经验: {mem_file}', file=sys.stderr)
    # stdout 输出全量基线相对路径，供调用方捕获
    try:
        print(baseline_file.resolve().relative_to(Path.cwd().resolve()).as_posix())
    except ValueError:
        print(str(baseline_file))


if __name__ == '__main__':
    main()