#!/usr/bin/env python3
"""Import functional test cases from a custom structured JSON format into Mega.

Input format:
[
  {
    "id": "TC_CP_001",
    "level": "P0",
    "module": ["产品成本配置", "页面初始化与展示"],
    "title": "【查】首次进入-...",
    "precondition": "...",
    "steps": ["step1", "step2"],
    "expected": ["expected1", "expected2"],
    "remark": "...",
    "tags": ["PC", "冒烟"]
  }
]

tags 兼容数组、逗号分隔字符串与 JSON 数组字符串，缺失时为空数组。
precondition 若误带 pc: 前缀会被幂等剥离。
module 为模块层级数组：一个元素即一层模块，名称原样使用（含 / 等任意
字符也不拆分）；兼容直接传字符串（视为单层模块）。

Usage:
  python ms_case_import.py <projectId> <templateId> <json-file>

上传成功后会输出用例ID清单到 <json-file同目录>/<同名>_case_ids.json，
格式 {"projectId": "...", "caseIds": [...], "total": N}，供后续关联需求使用。
"""

import copy
import json
import os
import sys
import urllib.request
import subprocess
import uuid
import time
from pathlib import Path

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
from case_fields import PREFIX_PC, parse_tags, strip_prefix  # noqa: E402

BASE_URL = os.environ.get('MEGA_BASE_URL', '').rstrip('/')
AK = os.environ.get('MEGA_ACCESS_KEY', '')
SK = os.environ.get('MEGA_SECRET_KEY', '')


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


def get_module_tree(project_id: str):
    """Get the full functional case module tree for a project."""
    path = f'/functional/case/module/tree/{project_id}'
    r = request_json('GET', path)
    return (r.get('data') or []) if isinstance(r, dict) else []

def find_module_in_tree(tree: list, name: str):
    """Find a module by name in the tree. Returns node or None."""
    for node in tree:
        if node.get('name') == name:
            return node
        children = node.get('children') or []
        found = find_module_in_tree(children, name)
        if found:
            return found
    return None


def find_module_at_level(tree: list, name: str):
    """只在当前层级按名称精确匹配模块（不递归下钻）。

    保证模块路径每一层都落在 XMind 对应的层级上，避免同名模块
    跨层误匹配/被合并到错误父节点。
    """
    for node in tree:
        if node.get('name') == name:
            return node
    return None


def create_module(project_id: str, name: str, parent_id: str):
    """Create a functional case module. Returns the created module data."""
    body = {
        'name': name,
        'projectId': project_id,
        'parentId': parent_id,
    }
    r = request_json('POST', '/functional/case/module/add', body)
    return (r.get('data') or {}) if r.get('code') == 100200 else {}


def module_parts(item: dict) -> list:
    """Normalize the `module` field to a list of verbatim level names.

    list → 逐层原样；str → 单层模块（节点内文字原样，含 / 也不拆）。
    """
    value = item.get('module', '')
    if isinstance(value, str):
        v = value.strip()
        return [v] if v else []
    return [str(m).strip() for m in (value or []) if str(m).strip()]


def resolve_module_path(project_id: str, parts: list):
    """Given module levels ['A','B','C'], create/ensure module tree and return leaf module ID.

    每层名称原样使用（含 / 等任意字符），不做任何拆分或解读。
    """
    if not parts:
        return 'root'

    tree = get_module_tree(project_id)
    current_tree = tree
    current_parent = 'NONE'

    for part in parts:
        found = find_module_at_level(current_tree, part)
        if found:
            current_parent = found.get('id')
            current_tree = found.get('children') or []
        else:
            new_mod = create_module(project_id, part, current_parent)
            current_parent = new_mod.get('id') if isinstance(new_mod, dict) else None
            if not current_parent:
                # Module might already exist — re-fetch tree and search
                tree = get_module_tree(project_id)
                found = find_module_in_tree(tree, part)
                if found:
                    current_parent = found.get('id')
                    current_tree = found.get('children') or []
                    continue
                print(f'  warning: failed to create/find module "{part}"', file=sys.stderr)
                return 'root'
            current_tree = []
    return current_parent


def convert_case(item: dict, project_id: str, template_id: str, version_id: str):
    """Convert one custom-format case to Mega format."""
    module_path = module_parts(item)
    title = item.get('title', '')[:255]
    precondition = strip_prefix(item.get('precondition'), PREFIX_PC)
    level = item.get('level', 'P2')
    case_id = item.get('id', '')
    remark = str(item.get('remark') or '').strip()
    steps_raw = item.get('steps') or []
    expected_raw = item.get('expected') or []

    # Use title directly without case_id prefix
    name = title

    # Convert steps + expected → Mega STEP format
    step_objects = []
    max_len = max(len(steps_raw), len(expected_raw))
    for i in range(max_len):
        desc = steps_raw[i] if i < len(steps_raw) else ''
        result = expected_raw[i] if i < len(expected_raw) else ''
        step_objects.append({
            'num': i,
            'desc': desc,
            'result': result,
        })

    # Build remark with id and original remark
    full_remark = remark
    if case_id:
        full_remark = f'[{case_id}] {remark}' if remark else f'[{case_id}]'

    return {
        'projectId': project_id,
        'templateId': template_id,
        'versionId': version_id,
        'moduleId': '',  # filled after resolve
        'name': name[:255],
        'caseEditType': 'STEP',
        'steps': json.dumps(step_objects, ensure_ascii=False),
        'prerequisite': precondition,
        'remark': full_remark,
        'aiCreate': False,
        'customFields': [
            {'fieldId': '910052030439424', 'value': level}
        ],
        'tags': parse_tags(item.get('tags')),
        '_module_path': module_path,  # temporary, removed before sending
    }


def create_case_via_curl(case_body: dict):
    """Create a functional case via multipart/form-data using curl."""
    import tempfile

    # Remove internal fields
    case_body.pop('_module_path', None)

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(case_body, f, ensure_ascii=False)
        json_file = f.name

    try:
        sig = signature()
        curl_cmd = [
            'curl', '-sS', '-X', 'POST',
            '-H', f'accessKey: {AK}',
            '-H', f'signature: {sig}',
            '-F', f'request=@{json_file};type=application/json',
            f'{BASE_URL}/functional/case/add',
        ]
        result = subprocess.run(curl_cmd, capture_output=True, timeout=30)
        if result.stdout:
            return json.loads(result.stdout.decode('utf-8', errors='replace'))
        return {'error': 'No response', 'data': None}
    except Exception as e:
        return {'error': str(e), 'data': None}
    finally:
        os.unlink(json_file)


def extract_case_id(resp):
    """从 /functional/case/add 响应中提取新建用例的ID（已确认：$.data.id 即用例ID）。"""
    if not isinstance(resp, dict):
        return None
    d = resp.get('data')
    if isinstance(d, dict):
        return d.get('id') or d.get('caseId')
    if isinstance(d, (str, int)):
        return str(d)
    return resp.get('id')


def plan_module_path(tree: list, parts: list):
    """只读比对：返回 (平台已存在的层级, 待创建的层级)，不创建任何模块。"""
    cur = tree
    existing = []
    for part in parts:
        node = find_module_at_level(cur, part)
        if not node:
            break
        existing.append(part)
        cur = node.get('children') or []
    return existing, parts[len(existing):]


def main():
    args = sys.argv[1:]
    flags = [a for a in args if a.startswith('--')]
    pos = [a for a in args if not a.startswith('--')]

    # 只读诊断：原样打印平台模块树（含节点字段名），不建模块不传用例
    if '--dump-tree' in flags:
        if len(pos) < 1:
            die(f'用法: {sys.argv[0]} <projectId> --dump-tree')
        tree = get_module_tree(pos[0])
        if tree:
            print(f'顶层节点字段: {sorted(tree[0].keys())}', file=sys.stderr)
        print(json.dumps(tree, ensure_ascii=False, indent=2))
        return

    if len(pos) != 3:
        die(f'用法: {sys.argv[0]} <projectId> <templateId> <json-file> [--plan]')

    project_id, template_id, file_path = pos

    # Resolve version ID
    version_id = os.environ.get('MEGA_DEFAULT_VERSION_ID', '')
    if not version_id:
        # Try to get from project's existing data
        version_id = '910034850570286'  # fallback for project 910017670701056
        print(f'警告: 使用默认 versionId ({version_id})', file=sys.stderr)

    # Load cases
    data = json.loads(Path(file_path).read_text(encoding='utf-8'))
    if isinstance(data, dict):
        data = [data]
    print(f'加载 {len(data)} 条用例', file=sys.stderr)

    # 只读诊断：逐层比对平台模块树，展示已存在/待创建，不建模块不传用例
    if '--plan' in flags:
        tree = get_module_tree(project_id)
        if tree:
            print(f'顶层节点字段: {sorted(tree[0].keys())}', file=sys.stderr)
        seen = []
        for item in data:
            parts = module_parts(item)
            if parts in seen:
                continue
            seen.append(parts)
            existing, missing = plan_module_path(tree, parts)
            print(
                f'模块 {parts} → 平台已存在 {existing or "无"}；待创建 {missing or "无"}',
                file=sys.stderr,
            )
        return

    # Module path cache: path_str → module_id
    module_cache = {}
    converted = []

    for item in data:
        parts = module_parts(item)
        cache_key = tuple(parts)
        if cache_key not in module_cache:
            mod_id = resolve_module_path(project_id, parts)
            module_cache[cache_key] = mod_id
            print(f'  模块 "{"/".join(parts)}" → {mod_id}', file=sys.stderr)

        case = convert_case(item, project_id, template_id, version_id)
        case['moduleId'] = module_cache[cache_key]
        converted.append(case)

    # Import cases
    success = 0
    fail = 0
    results = []
    case_ids = []
    for i, case in enumerate(converted):
        r = create_case_via_curl(case)
        ok = r.get('code') == 100200
        if ok:
            success += 1
            cid = extract_case_id(r)
            if cid:
                case_ids.append(str(cid))
        else:
            fail += 1
            msg = r.get('message', r.get('error', str(r)))
            print(f'  [{i+1}] FAIL: {case["name"][:60]} — {msg}', file=sys.stderr)
        results.append(r)

    print(f'\n导入完成: 成功 {success}, 失败 {fail}', file=sys.stderr)

    # 记录用例ID，供后续关联需求使用（demand create 的 selectIds）
    if case_ids:
        ids_file = Path(file_path).with_suffix('').with_name(Path(file_path).stem + '_case_ids.json')
        ids_file.write_text(json.dumps({
            'projectId': project_id,
            'versionId': version_id,
            'caseIds': case_ids,
            'total': len(case_ids),
        }, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'用例ID清单: {ids_file}（共 {len(case_ids)} 条）', file=sys.stderr)
    else:
        print('警告: 未从响应中解析到用例ID，无法自动关联需求', file=sys.stderr)

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
