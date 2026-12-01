#!/usr/bin/env python3
"""创建需求（迭代）并关联已上传的功能用例。

直接调用 /case/demand/add，selectIds 关联用例，不做名称查重。
name 传版本号（如 v2.4.0）；totalCount 自动查询用例列表总数（非 selectIds 条数）。
需求只关联本次上传的增量用例（新增+修改）；最新全量用例在平台用例列表查看。

用例ID来源二选一：
  --case-ids-file <file>   读取 ms_case_import.py 生成的 *_case_ids.json
  --case-ids "id1,id2"     直接指定

Usage:
  python ms_demand_create.py <projectId> <name> --case-ids-file <version>/docs/tmp/tmp_import_case_ids.json
  python ms_demand_create.py <projectId> <name> --case-ids "id1,id2" [--description "..."]
"""

import json
import os
import sys
import uuid
import time
import urllib.request
import urllib.error
import subprocess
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
DEMAND_ADD_PATH = os.environ.get('MEGA_DEMAND_CREATE_PATH', '/case/demand/add')
FUNCTIONAL_CASE_LIST_PATH = os.environ.get('MEGA_FUNCTIONAL_CASE_LIST_PATH', '/functional/case/page')


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def signature():
    plain = f"{AK}|{uuid.uuid4()}|{int(time.time()*1000)}"
    p = subprocess.run([
        'openssl', 'enc', '-aes-128-cbc',
        '-K', SK.encode().hex(), '-iv', AK.encode().hex(),
        '-base64', '-A', '-nosalt'
    ], input=plain.encode(), capture_output=True, check=True)
    return p.stdout.decode().strip()


def request_json(method, path, body=None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode('utf-8')
    headers = {
        'Content-Type': 'application/json',
        'accessKey': AK,
        'signature': signature()
    }
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode('utf-8', errors='replace'))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode('utf-8', errors='replace'))
        except Exception:
            return {'code': e.code, 'message': str(e), 'data': None}


def query_case_total(project_id):
    """查询项目下功能用例列表总数（/functional/case/page 的 $.data.total）。"""
    body = {'current': 1, 'pageSize': 1, 'projectId': project_id}
    r = request_json('POST', FUNCTIONAL_CASE_LIST_PATH, body)
    data = r.get('data') if isinstance(r, dict) else None
    if isinstance(data, dict):
        return data.get('total') or data.get('itemCount')
    return None


def create_demand(project_id, name, case_ids, total_count, description=''):
    body = {
        'projectId': project_id,
        'name': name,
        'moduleId': 'root',
        'description': description,
        'demandAssociateCaseRequest': {
            'excludeIds': [],
            'selectIds': case_ids,
            'selectAll': False,
            'moduleIds': [],
            'refId': '',
            'sourceType': 'FUNCTIONAL',
            'projectId': project_id,
            'totalCount': total_count,
            'condition': {
                'keyword': '',
                'filter': {},
                'viewId': '',
                'combineSearch': {'searchMode': 'AND', 'conditions': []},
            },
        },
    }
    return request_json('POST', DEMAND_ADD_PATH, body)


def main():
    if len(sys.argv) < 3:
        die(f'用法: {sys.argv[0]} <projectId> <name> (--case-ids-file <file> | --case-ids "id1,id2") [--description "..."]')

    project_id, name = sys.argv[1], sys.argv[2]
    case_ids_file = None
    case_ids_arg = None
    description = ''

    args = sys.argv[3:]
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--case-ids-file':
            i += 1
            case_ids_file = args[i]
        elif a == '--case-ids':
            i += 1
            case_ids_arg = args[i]
        elif a == '--description':
            i += 1
            description = args[i]
        else:
            die(f'未知参数: {a}')
        i += 1

    # 解析用例ID
    if case_ids_file:
        data = json.loads(Path(case_ids_file).read_text(encoding='utf-8'))
        case_ids = [str(x) for x in data.get('caseIds') or []]
    elif case_ids_arg:
        case_ids = [x.strip() for x in case_ids_arg.split(',') if x.strip()]
    else:
        die('需要 --case-ids-file 或 --case-ids')
    if not case_ids:
        die('用例ID列表为空，无法关联需求')

    # totalCount 取用例列表查询总数（非 selectIds 条数），查询失败时降级用 selectIds 条数
    total_count = query_case_total(project_id)
    if total_count is None:
        print(f'警告: 无法查询用例列表总数，totalCount 降级使用 selectIds 条数 ({len(case_ids)})', file=sys.stderr)
        total_count = len(case_ids)

    r = create_demand(project_id, name, case_ids, total_count, description)
    if r.get('code') == 100200:
        demand_id = r.get('data')
        print(f'✅ 需求创建成功: 「{name}」(ID: {demand_id})，关联用例 {len(case_ids)} 条（totalCount={total_count}）')
    else:
        die(f'❌ 需求创建失败: {r.get("message", str(r))}')


if __name__ == '__main__':
    main()
