#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""删除 Mega 平台上的废弃功能用例（需求删除功能后的基线清理）。

安全设计（先识别、用户确认后再删除）：
  1. 默认 dry-run：只逐条回读详情核对并打印待删清单，不发起任何删除请求
  2. 必须显式传 --yes 才执行删除（--yes 只能在用户通过 AskUserQuestion 确认后使用）
  3. 遇失败即熔断：删除不可恢复，任一条失败即停止后续删除，剩余转入 *_pending_deletes.json 供手动处理
  4. 删除成功后同步 .memory/case-baseline.json（移除已删用例，避免下次误判）

输入清单（Phase 2 废弃识别产物，格式见 PARSING-RULES.md「废弃用例识别」）：
[
  {
    "caseId": "922301316472832",     # 必填，来自基线真实 ID
    "module": ["订单", "导出"],       # 可选，展示用
    "title": "导出订单-选择区间...",   # 可选，展示用（以平台回读标题为准）
    "level": "P2",                    # 可选
    "reason": "v2.4.0 需求明确移除区间导出功能"  # 必填，需求依据
  }
]

用法:
  python ms_case_delete.py <projectId> <deprecated_cases.json>           # dry-run 预览
  python ms_case_delete.py <projectId> <deprecated_cases.json> --yes     # 确认后执行删除
  python ms_case_delete.py <projectId> --case-ids <id1,id2> --yes        # 按ID直接删（同样需 --yes）

删除接口默认 GET /functional/case/delete/{id}（与 add/update 同鉴权）。
不同实例路径/方法可能不同，可用环境变量覆盖：
  MEGA_FUNCTIONAL_CASE_DELETE_PATH    默认 /functional/case/delete/{id}
  MEGA_FUNCTIONAL_CASE_DELETE_METHOD  默认 GET（路径不含 {id} 时以 JSON body 传 id/projectId）

产物：
  <清单同目录>/<同名>_delete_report.json    删除结果（deleted/failed/skipped）
  <清单同目录>/<同名>_pending_deletes.json  熔断后剩余待删清单（仅失败时产生）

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

BASE_URL = os.environ.get('MEGA_BASE_URL', '').rstrip('/')
AK = os.environ.get('MEGA_ACCESS_KEY', '')
SK = os.environ.get('MEGA_SECRET_KEY', '')

DELETE_PATH = os.environ.get('MEGA_FUNCTIONAL_CASE_DELETE_PATH', '/functional/case/delete/{id}')
DELETE_METHOD = os.environ.get('MEGA_FUNCTIONAL_CASE_DELETE_METHOD', 'GET').upper()
DETAIL_PATH = os.environ.get('MEGA_FUNCTIONAL_CASE_DETAIL_PATH', '/functional/case/detail/{id}')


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
            + '\n\n请先编辑项目根目录下的 .env 文件，填写实际的 Mega 连接信息后再删除用例。'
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
    except Exception as e:
        return {'error': str(e), 'data': None}


def get_case_detail(case_id):
    r = request_json('GET', DETAIL_PATH.replace('{id}', case_id))
    return r.get('data') if isinstance(r, dict) else None


def delete_case(project_id, case_id):
    """调用删除接口。路径含 {id} 则替换；否则以 JSON body 传 id/projectId。"""
    if '{id}' in DELETE_PATH:
        path = DELETE_PATH.replace('{id}', case_id)
        body = None
    else:
        path = DELETE_PATH
        body = {'id': case_id, 'projectId': project_id}
    return request_json(DELETE_METHOD, path, body)


def is_ok(resp):
    return isinstance(resp, dict) and resp.get('code') == 100200


def resp_msg(resp):
    return (resp or {}).get('message') or (resp or {}).get('error') or str(resp)


def load_targets(args):
    """归一化待删目标：[{caseId, module, title, level, reason}]，caseId 去重。"""
    if args.case_ids:
        items = [{'caseId': cid.strip(), 'reason': '--case-ids 手动指定'}
                 for cid in args.case_ids.split(',') if cid.strip()]
    elif args.json_file:
        raw = json.loads(Path(args.json_file).read_text(encoding='utf-8-sig'))
        if isinstance(raw, dict):
            raw = raw.get('cases') or [raw]
        items = raw if isinstance(raw, list) else []
    else:
        die('需要 <deprecated_cases.json> 或 --case-ids <id1,id2>')

    targets, seen = [], set()
    for i, item in enumerate(items, 1):
        if not isinstance(item, dict):
            die(f'清单第 {i} 项不是对象: {item!r}')
        cid = str(item.get('caseId') or '').strip()
        if not cid:
            die(f'清单第 {i} 项缺少 caseId（删除必须携带基线真实 ID，禁止编造）')
        if not str(item.get('reason') or '').strip():
            die(f'清单第 {i} 项（caseId={cid}）缺少 reason（删除必须有需求依据）')
        if cid in seen:
            print(f'warning: caseId {cid} 重复，已跳过', file=sys.stderr)
            continue
        seen.add(cid)
        targets.append({
            'caseId': cid,
            'module': item.get('module') or [],
            'title': item.get('title') or '',
            'level': item.get('level') or '',
            'reason': str(item.get('reason')).strip(),
        })
    if not targets:
        die('待删清单为空')
    return targets


def sync_memory_baseline(project_id, deleted_ids):
    """从 .memory/case-baseline.json 移除已删用例，保持基线与平台一致。"""
    mem_file = Path.cwd() / '.memory' / 'case-baseline.json'
    if not mem_file.exists():
        return
    try:
        mem = json.loads(mem_file.read_text(encoding='utf-8'))
        proj = (mem.get('projects') or {}).get(project_id)
        if not isinstance(proj, dict) or not isinstance(proj.get('cases'), list):
            return
        before = len(proj['cases'])
        proj['cases'] = [c for c in proj['cases'] if str(c.get('caseId') or '') not in deleted_ids]
        proj['total'] = len(proj['cases'])
        proj['deletedAt'] = datetime.now().isoformat(timespec='seconds')
        mem_file.write_text(json.dumps(mem, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'基线已同步: {mem_file}（移除 {before - len(proj["cases"])} 条已删用例）', file=sys.stderr)
    except (ValueError, OSError) as e:
        print(f'warning: 基线同步失败（不影响删除结果）: {e}', file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description='删除废弃功能用例（默认 dry-run，--yes 才执行）')
    parser.add_argument('project_id', help='目标项目 ID（必须与基线项目一致）')
    parser.add_argument('json_file', nargs='?', help='废弃用例清单 JSON（Phase 2 识别产物）')
    parser.add_argument('--case-ids', help='直接指定待删 caseId，逗号分隔（与 json_file 二选一）')
    parser.add_argument('--yes', action='store_true',
                        help='执行删除。仅在用户已逐条确认废弃清单后使用；缺省为 dry-run 预览')
    args = parser.parse_args()

    check_env()
    targets = load_targets(args)
    print(f'待删用例 {len(targets)} 条 | 项目 {args.project_id} | 接口 {DELETE_METHOD} {DELETE_PATH}', file=sys.stderr)

    # 逐条回读详情核对：确认用例存在、展示平台当前标题（以平台为准）
    verified, skipped = [], []
    for t in targets:
        detail = get_case_detail(t['caseId'])
        if not isinstance(detail, dict) or not detail:
            print(f'  [跳过] {t["caseId"]} 平台已不存在或无法读取（可能已被删除）', file=sys.stderr)
            skipped.append({**t, 'skipReason': '平台已不存在或详情读取失败'})
            continue
        t['platformTitle'] = detail.get('name') or t['title']
        t['platformModuleId'] = detail.get('moduleId') or ''
        verified.append(t)
        mod = '/'.join(t['module']) if isinstance(t['module'], list) else str(t['module'])
        print(f'  [核对] {t["caseId"]} | {t["platformTitle"]} | 模块 {mod or "(根)"} | 依据: {t["reason"]}', file=sys.stderr)

    if not args.yes:
        print(f'\n[dry-run] 核对通过 {len(verified)} 条，跳过 {len(skipped)} 条。未执行任何删除。', file=sys.stderr)
        print('用户确认后再执行: 追加 --yes 参数（或 ms.py functional-case delete <caseId> 单条删除）', file=sys.stderr)
        print(json.dumps({'mode': 'dry-run', 'verified': verified, 'skipped': skipped},
                         ensure_ascii=False, indent=2))
        return

    if not verified:
        print('无可删除用例（全部已不存在），结束', file=sys.stderr)
        return

    # 执行删除：遇失败即熔断（删除不可恢复，失败后剩余转待删清单供人工处理）
    deleted, failed, pending = [], [], []
    delete_enabled = True
    for i, t in enumerate(verified):
        if not delete_enabled:
            pending.append(t)
            continue
        r = delete_case(args.project_id, t['caseId'])
        if is_ok(r):
            deleted.append(t)
            print(f'  [{i+1}/{len(verified)}] 已删除: {t["caseId"]} {t["platformTitle"]}', file=sys.stderr)
            if len(deleted) == 1:
                # 首条回读验证：确认平台真的删掉了（软删除/接口假成功时给出告警）
                after = get_case_detail(t['caseId'])
                if isinstance(after, dict) and after:
                    print('warning: 删除后仍能读到详情，平台可能是软删除或删除接口未生效，请人工核对', file=sys.stderr)
        else:
            failed.append({**t, 'error': resp_msg(r)})
            print(f'  [{i+1}/{len(verified)}] DELETE FAIL: {t["caseId"]} — {resp_msg(r)}', file=sys.stderr)
            # 任一条失败即熔断：接口路径/方法可能不对，或平台状态异常，剩余交人工处理
            delete_enabled = False
            print(f'\n⚠️ 删除失败（{DELETE_METHOD} {DELETE_PATH}），已停止后续删除。', file=sys.stderr)
            print('   剩余用例转入待删清单供手动处理。如路径/方法不同，请设置', file=sys.stderr)
            print('   MEGA_FUNCTIONAL_CASE_DELETE_PATH / MEGA_FUNCTIONAL_CASE_DELETE_METHOD 后重试。', file=sys.stderr)

    # 结果报告
    out_base = Path(args.json_file).with_suffix('') if args.json_file else Path.cwd() / 'manual_delete'
    report = {
        'projectId': args.project_id,
        'deletedAt': datetime.now().isoformat(timespec='seconds'),
        'deleted': deleted, 'failed': failed, 'skipped': skipped, 'pending': pending,
        'total': len(targets),
    }
    report_file = out_base.with_name(out_base.name + '_delete_report.json')
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'\n删除完成: 成功 {len(deleted)} | 失败 {len(failed)} | 跳过 {len(skipped)} | 熔断待处理 {len(pending)}', file=sys.stderr)
    print(f'删除报告: {report_file}', file=sys.stderr)

    if pending:
        pending_file = out_base.with_name(out_base.name + '_pending_deletes.json')
        pending_file.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'待删清单（删除接口不可用，需手动处理 {len(pending)} 条）: {pending_file}', file=sys.stderr)

    if deleted:
        sync_memory_baseline(args.project_id, {t['caseId'] for t in deleted})

    print(json.dumps(report, ensure_ascii=False, indent=2))
    if failed or pending:
        sys.exit(2)


if __name__ == '__main__':
    main()
