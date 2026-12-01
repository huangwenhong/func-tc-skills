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
    "tags": ["PC", "冒烟"],
    "caseId": ""
  }
]

caseId 非空→修改（走 /functional/case/update，先读详情合并保留其它字段）；为空→新增（走 /functional/case/add）。
tags 兼容数组、逗号分隔字符串与 JSON 数组字符串，缺失时为空数组。
precondition 若误带 pc: 前缀会被幂等剥离。
level（P0-P3）写入 customFields 的“用例等级”字段，其 fieldId 从项目模板
字段接口动态解析（见 resolve_level_field）——不同项目模板的字段 ID 不同，
写死会导致平台丢弃该值、用例列表里看不到等级。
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
from case_fields import PREFIX_PC, parse_tags, strip_prefix  # noqa: E402

BASE_URL = os.environ.get('MEGA_BASE_URL', '').rstrip('/')
AK = os.environ.get('MEGA_ACCESS_KEY', '')
SK = os.environ.get('MEGA_SECRET_KEY', '')

# 项目模板字段接口：用例等级（P0-P3）字段的权威来源
TEMPLATE_FIELD_PATH = os.environ.get(
    'MEGA_FUNCTIONAL_TEMPLATE_FIELD_PATH',
    '/functional/case/default/template/field/{projectId}',
)

# 功能用例更新接口（修改回写）；不同实例路径可能不同，支持 env 覆盖
UPDATE_PATH = os.environ.get('MEGA_FUNCTIONAL_CASE_UPDATE_PATH', '/functional/case/update')
DETAIL_PATH = os.environ.get('MEGA_FUNCTIONAL_CASE_DETAIL_PATH', '/functional/case/detail/{id}')

# 模板字段接口未定位到等级字段时的兜底 fieldId
_FALLBACK_LEVEL_FIELD_ID = '910052030439424'

# 识别等级字段用的名称关键字（小写比较）
_LEVEL_NAME_KEYWORDS = ('用例等级', '等级', '优先级', 'priority', 'level')

# 字段对象里可能承载名称 / 选项的键名（兼容不同接口返回风格）
_FIELD_NAME_KEYS = ('name', 'fieldName', 'label', 'title', 'fieldLabel', 'desc')
_FIELD_OPTION_KEYS = ('options', 'optionList', 'fieldOptions', 'values', 'customFieldOptions')
_OPTION_LABEL_KEYS = ('name', 'label', 'title', 'text', 'value')
_OPTION_VALUE_KEYS = ('value',)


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


def _text(value) -> str:
    """None 安全的字符串化"""
    return '' if value is None else str(value).strip()


def _pick(obj: dict, keys) -> str:
    """按优先级取第一个非空字段值"""
    for key in keys:
        text = _text(obj.get(key))
        if text:
            return text
    return ''


def get_template_fields(project_id: str):
    """Get the project's functional case template fields."""
    path = TEMPLATE_FIELD_PATH.replace('{projectId}', project_id)
    r = request_json('GET', path)
    return r.get('data') if isinstance(r, dict) else None


# 字段对象里可能承载 id 的键名（不同项目模板的字段对象可能只给 fieldId）
_FIELD_ID_KEYS = ('id', 'fieldId', 'customFieldId')


def _field_id(field) -> str:
    """取字段的 id：兼容只返回 fieldId 的模板字段接口"""
    return _pick(field or {}, _FIELD_ID_KEYS)


def _walk_field_nodes(node, out: list):
    """递归收集接口返回中所有“像字段”的 dict（有 id 且有名称）。

    选项列表不参与收集，避免选项对象被误当成字段。
    """
    if isinstance(node, dict):
        if _field_id(node) and _pick(node, _FIELD_NAME_KEYS):
            out.append(node)
        for key, value in node.items():
            if key in _FIELD_OPTION_KEYS:
                continue
            if isinstance(value, (dict, list)):
                _walk_field_nodes(value, out)
    elif isinstance(node, list):
        for item in node:
            _walk_field_nodes(item, out)


def _descendant_field_ids(node) -> set:
    """字段节点下挂的其他字段 id 集合（用于区分“字段”与“字段分组”）"""
    ids = set()

    def collect(current):
        if isinstance(current, dict):
            for key, value in current.items():
                if key in _FIELD_OPTION_KEYS:
                    continue
                collect(value)
            if _field_id(current):
                ids.add(_field_id(current))
        elif isinstance(current, list):
            for item in current:
                collect(item)

    for key, value in (node or {}).items():
        if key in _FIELD_OPTION_KEYS:
            continue
        collect(value)
    ids.discard(_field_id(node))
    return ids


def _field_options(field: dict) -> list:
    """取字段的候选取值列表（下拉/单选类字段才有）"""
    for key in _FIELD_OPTION_KEYS:
        value = field.get(key)
        if isinstance(value, list) and value:
            return value
    return []


def _option_label(option) -> str:
    if isinstance(option, dict):
        return _pick(option, _OPTION_LABEL_KEYS)
    return _text(option)


def _option_value(option) -> str:
    if isinstance(option, dict):
        for key in _OPTION_VALUE_KEYS:
            if option.get(key) not in (None, ''):
                return _text(option[key])
        return ''
    return _text(option)


_LEVEL_FIELD_CACHE = {}


def resolve_level_field(project_id: str) -> dict:
    """从项目模板字段中定位“用例等级”字段，返回原始字段 dict；定位失败返回 {}。

    等级字段的 fieldId 因项目模板而异，硬编码会导致平台丢弃 customFields，
    表现为用例上传成功但列表里没有等级。
    """
    if project_id in _LEVEL_FIELD_CACHE:
        return _LEVEL_FIELD_CACHE[project_id]

    try:
        data = get_template_fields(project_id)
    except Exception as e:
        print(f'warning: 读取项目模板字段失败({e})，回退到内置等级字段', file=sys.stderr)
        data = None

    nodes = []
    _walk_field_nodes(data, nodes)
    matched = [
        n for n in nodes
        if any(k in _pick(n, _FIELD_NAME_KEYS).lower() for k in _LEVEL_NAME_KEYWORDS)
    ]
    # 多个候选时优先带选项的字段，其次排除字段分组，最后取名称最短的（更像叶子字段）
    matched.sort(key=lambda f: (
        0 if _field_options(f) else 1,
        1 if _descendant_field_ids(f) else 0,
        len(_pick(f, _FIELD_NAME_KEYS)),
    ))

    field = matched[0] if matched else {}
    _LEVEL_FIELD_CACHE[project_id] = field
    return field


def map_level_value(level: str, field: dict) -> str:
    """把 P0-P3 映射为模板字段实际接受的取值。

    选项标签形如 P0 / P0-核心 / 0 且选项带 value 时取其 value；否则原样沿用
    P0-P3 文本（与历史行为一致，平台多数模板直接接受该文本）。
    """
    level = _text(level).upper()
    if not level:
        return 'P2'
    bare = level.lstrip('P')
    for option in _field_options(field):
        label = _option_label(option).upper()
        if not label:
            continue
        if label.startswith(level) or label.lstrip('P').startswith(bare):
            return _option_value(option) or level
    return level


def build_level_custom_field(project_id: str, level: str) -> dict:
    """构造上传用的等级 customFields 条目：fieldId 取自项目模板，value 按选项映射"""
    field = resolve_level_field(project_id)
    if not field:
        return {'fieldId': _FALLBACK_LEVEL_FIELD_ID, 'value': _text(level) or 'P2'}
    return {'fieldId': _field_id(field), 'value': map_level_value(level, field)}


def describe_level_field(project_id: str) -> str:
    """诊断信息：等级字段解析结果（供上传日志/--dump-fields 使用）"""
    field = resolve_level_field(project_id)
    if not field:
        return (
            'warning: 未从项目模板字段中定位到“用例等级”字段，'
            f'回退到内置 fieldId {_FALLBACK_LEVEL_FIELD_ID}（等级可能不显示）。'
            '可用 --dump-fields 核对模板字段。'
        )
    options = [_option_label(o) or _option_value(o) for o in _field_options(field)]
    return (
        f'用例等级字段: fieldId={_field_id(field)} '
        f'名称={_pick(field, _FIELD_NAME_KEYS)} 选项={options or "未提供"}'
    )


def verify_case_level(case_id: str, expected_level: str):
    """回读用例详情，校验平台是否真的落库了等级"""
    r = request_json('GET', f'/functional/case/detail/{case_id}')
    detail = r.get('data') if isinstance(r, dict) else None
    if not isinstance(detail, dict):
        print(f'warning: 等级校验无法读取用例 {case_id} 详情', file=sys.stderr)
        return
    actual = _text(detail.get('functionalPriority') or detail.get('priority'))
    print(
        f'等级校验: 用例 {case_id} functionalPriority={actual or "（空）"} 期望={expected_level}',
        file=sys.stderr,
    )
    if not actual:
        print(
            'warning: 平台详情未返回用例等级（functionalPriority 为空），'
            '请执行 `ms_case_import.py <projectId> --dump-fields` 核对模板中的'
            '“用例等级”字段及其选项值。',
            file=sys.stderr,
        )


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
    level = _text(item.get('level')).upper() or 'P2'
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
        'customFields': [build_level_custom_field(project_id, level)],
        'tags': parse_tags(item.get('tags')),
        '_module_path': module_path,  # temporary, removed before sending
        '_case_id': _text(item.get('caseId')),  # 平台用例ID，非空→走 update
    }


def _post_case_multipart(case_body: dict, path: str):
    """以 multipart/form-data 通过 curl 提交用例到指定接口（add/update 共用）。"""
    import tempfile

    # Remove internal fields
    case_body.pop('_module_path', None)
    case_body.pop('_case_id', None)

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
            f'{BASE_URL}{path}',
        ]
        result = subprocess.run(curl_cmd, capture_output=True, timeout=30)
        if result.stdout:
            return json.loads(result.stdout.decode('utf-8', errors='replace'))
        return {'error': 'No response', 'data': None}
    except Exception as e:
        return {'error': str(e), 'data': None}
    finally:
        os.unlink(json_file)


def create_case_via_curl(case_body: dict):
    """Create a functional case via multipart/form-data using curl."""
    return _post_case_multipart(case_body, '/functional/case/add')


def update_case_via_curl(case_body: dict):
    """Update an existing functional case（body 必须含平台 id）。"""
    return _post_case_multipart(case_body, UPDATE_PATH)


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


def fetch_case_detail(case_id: str):
    """读取平台用例详情（修改回写前用于合并保留其它字段）。"""
    r = request_json('GET', DETAIL_PATH.replace('{id}', case_id))
    return r.get('data') if isinstance(r, dict) else None


def _as_list(value):
    """customFields 兼容数组与 JSON 字符串。"""
    if isinstance(value, str):
        try:
            value = json.loads(value or '[]')
        except ValueError:
            return []
    return value if isinstance(value, list) else []


def merge_custom_fields(existing_fields, new_fields):
    """保留平台已有其它自定义字段，仅按 fieldId 覆盖/追加本流程管理的字段（等级）。"""
    new_by_id = {}
    for f in _as_list(new_fields):
        if isinstance(f, dict):
            fid = _text(f.get('fieldId') or f.get('id'))
            if fid:
                new_by_id[fid] = f
    result, seen = [], set()
    for f in _as_list(existing_fields):
        if not isinstance(f, dict):
            continue
        fid = _text(f.get('fieldId') or f.get('id'))
        if fid in new_by_id:
            result.append(new_by_id[fid])
            seen.add(fid)
        else:
            result.append(f)
    for fid, f in new_by_id.items():
        if fid not in seen:
            result.append(f)
    return result


def merge_for_update(existing: dict, new_body: dict) -> dict:
    """以 add 同构报文为基础，回填平台 id，并保留 existing 中本流程不管理的字段。

    只覆盖 name/steps/prerequisite/remark/tags/moduleId/等级 等管理字段，
    其它 customFields、description、附件等沿用平台已有值，避免整条覆盖丢字段。
    """
    body = copy.deepcopy(new_body)
    body.pop('_module_path', None)
    case_id = body.pop('_case_id', '')
    body['id'] = case_id or (existing or {}).get('id')
    if isinstance(existing, dict):
        for key in ('description', 'textDescription', 'expectedResult', 'attachments'):
            if key in existing and key not in body:
                body[key] = existing[key]
        body['customFields'] = merge_custom_fields(existing.get('customFields'), new_body.get('customFields'))
        for key in ('versionId', 'templateId'):
            if not body.get(key) and existing.get(key):
                body[key] = existing[key]
    return body


def body_from_detail(d: dict) -> dict:
    """把平台详情映射为 add 同构报文（用于 --probe-update 的原内容回写探测）。"""
    return {
        'projectId': d.get('projectId'),
        'templateId': d.get('templateId'),
        'versionId': d.get('versionId'),
        'moduleId': d.get('moduleId'),
        'name': d.get('name'),
        'caseEditType': d.get('caseEditType') or 'STEP',
        'steps': d.get('steps') or '[]',
        'prerequisite': d.get('prerequisite') or '',
        'remark': d.get('remark') or d.get('description') or '',
        'tags': d.get('tags') or [],
        'customFields': _as_list(d.get('customFields')),
        '_case_id': _text(d.get('id')),
    }


def probe_update(project_id: str, case_id: str):
    """探测更新接口：detail → 原内容 update → detail 比对，打印接口是否可用。"""
    existing = fetch_case_detail(case_id)
    if not isinstance(existing, dict) or not existing:
        die(f'无法读取用例 {case_id} 详情，探测中止')
    body = merge_for_update(existing, body_from_detail(existing))
    print(f'探测更新接口: {UPDATE_PATH}（用例 {case_id}，原内容回写）', file=sys.stderr)
    r = update_case_via_curl(body)
    ok = isinstance(r, dict) and r.get('code') == 100200
    after = fetch_case_detail(case_id) or {}
    same_name = (after.get('name') == existing.get('name'))
    if ok:
        print(f'✅ 更新接口可用: code=100200，回读标题一致={same_name}', file=sys.stderr)
    else:
        msg = (r or {}).get('message', (r or {}).get('error', str(r)))
        print(f'❌ 更新接口不可用: {msg}', file=sys.stderr)
        print('   如路径不同，请设置 MEGA_FUNCTIONAL_CASE_UPDATE_PATH 后重试。', file=sys.stderr)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return ok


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

    # 探测更新接口（修改回写前置验证）: ms_case_import.py <projectId> --probe-update <caseId>
    if '--probe-update' in args:
        idx = args.index('--probe-update')
        if idx + 1 >= len(args):
            die(f'用法: {sys.argv[0]} <projectId> --probe-update <caseId>')
        probe_case_id = args[idx + 1]
        rest = args[:idx] + args[idx + 2:]
        probe_pos = [a for a in rest if not a.startswith('--')]
        if not probe_pos:
            die(f'用法: {sys.argv[0]} <projectId> --probe-update <caseId>')
        probe_update(probe_pos[0], probe_case_id)
        return

    flags = [a for a in args if a.startswith('--')]
    pos = [a for a in args if not a.startswith('--')]

    # 只读诊断：打印项目模板字段（含字段名/选项），用于核对“用例等级”字段
    if '--dump-fields' in flags:
        if len(pos) < 1:
            die(f'用法: {sys.argv[0]} <projectId> --dump-fields')
        print(describe_level_field(pos[0]), file=sys.stderr)
        try:
            data = get_template_fields(pos[0])
        except Exception as e:
            die(f'读取项目模板字段失败: {e}')
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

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
        die(f'用法: {sys.argv[0]} <projectId> <templateId> <json-file> [--plan] | <projectId> --dump-tree | <projectId> --dump-fields | <projectId> --probe-update <caseId>')

    project_id, template_id, file_path = pos

    # Resolve version ID
    version_id = os.environ.get('MEGA_DEFAULT_VERSION_ID', '')
    if not version_id:
        print('警告: 未设置 MEGA_DEFAULT_VERSION_ID，versionId 传空；如平台要求指定版本，请设置该环境变量', file=sys.stderr)

    # Load cases
    data = json.loads(Path(file_path).read_text(encoding='utf-8'))
    if isinstance(data, dict):
        data = [data]
    print(f'加载 {len(data)} 条用例', file=sys.stderr)
    print(describe_level_field(project_id), file=sys.stderr)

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
        n_update = sum(1 for it in data if _text(it.get('caseId')))
        print(f'变更分类: 新增 {len(data) - n_update} | 修改 {n_update}', file=sys.stderr)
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

    # Import cases：caseId 非空→update（修改），否则→add（新增）
    add_success = add_fail = 0
    upd_success = upd_fail = 0
    results = []
    created_ids = []
    updated_ids = []
    first_created = None
    update_enabled = True
    probe_done = False
    fallback_updates = []  # 更新接口不可用时，待手动处理的修改清单

    for i, case in enumerate(converted):
        expected_level = case['customFields'][0]['value']
        platform_id = case.get('_case_id')
        if platform_id:
            # 修改：先读详情合并保留其它字段，再 update
            if not update_enabled:
                fallback_updates.append(case)
                results.append({'skipped': 'update-disabled', 'id': platform_id, 'name': case['name']})
                continue
            existing = fetch_case_detail(platform_id)
            body = merge_for_update(existing, case)
            r = update_case_via_curl(body)
            ok = isinstance(r, dict) and r.get('code') == 100200
            if not probe_done:
                probe_done = True
                if not ok:
                    update_enabled = False
                    msg = (r or {}).get('message', (r or {}).get('error', str(r)))
                    print(f'\n⚠️ 更新接口探测失败（{UPDATE_PATH}）：{msg}', file=sys.stderr)
                    print('   已停止修改回写，剩余修改用例转入“修改清单”供手动处理；新增用例不受影响。', file=sys.stderr)
                    print('   可执行 --probe-update <caseId> 核对接口，或设置 MEGA_FUNCTIONAL_CASE_UPDATE_PATH。', file=sys.stderr)
            if ok:
                upd_success += 1
                updated_ids.append(str(platform_id))
                if first_created is None:
                    first_created = (str(platform_id), expected_level)
            else:
                upd_fail += 1
                msg = (r or {}).get('message', (r or {}).get('error', str(r)))
                print(f'  [{i+1}] UPDATE FAIL: {case["name"][:60]} — {msg}', file=sys.stderr)
                if not update_enabled:
                    fallback_updates.append(case)
            results.append(r)
        else:
            r = create_case_via_curl(case)
            ok = isinstance(r, dict) and r.get('code') == 100200
            if ok:
                add_success += 1
                cid = extract_case_id(r)
                if cid:
                    created_ids.append(str(cid))
                    if first_created is None:
                        first_created = (str(cid), expected_level)
            else:
                add_fail += 1
                msg = (r or {}).get('message', (r or {}).get('error', str(r)))
                print(f'  [{i+1}] ADD FAIL: {case["name"][:60]} — {msg}', file=sys.stderr)
            results.append(r)

    print(f'\n导入完成: 新增 成功 {add_success}/失败 {add_fail}，修改 成功 {upd_success}/失败 {upd_fail}', file=sys.stderr)

    # 抽样回读用例详情，确认等级真的落了库（失败不影响已完成的导入）
    if first_created:
        try:
            verify_case_level(*first_created)
        except Exception as e:
            print(f'warning: 等级校验失败: {e}', file=sys.stderr)

    # 更新接口不可用时，输出修改清单供手动处理
    if fallback_updates:
        fallback_file = Path(file_path).with_suffix('').with_name(Path(file_path).stem + '_pending_updates.json')
        pending = [{
            'caseId': c.get('_case_id'),
            'module': c.get('_module_path'),
            'title': c.get('name'),
            'level': (c.get('customFields') or [{}])[0].get('value'),
            'prerequisite': c.get('prerequisite'),
            'steps': json.loads(c.get('steps') or '[]'),
            'remark': c.get('remark'),
            'tags': c.get('tags'),
        } for c in fallback_updates]
        fallback_file.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'修改清单（更新接口不可用，需手动处理 {len(pending)} 条）: {fallback_file}', file=sys.stderr)

    # 记录用例ID（新建+修改），供后续关联需求使用（demand create 的 selectIds）
    case_ids = created_ids + updated_ids
    if case_ids:
        ids_file = Path(file_path).with_suffix('').with_name(Path(file_path).stem + '_case_ids.json')
        ids_file.write_text(json.dumps({
            'projectId': project_id,
            'versionId': version_id,
            'caseIds': case_ids,
            'created': created_ids,
            'updated': updated_ids,
            'total': len(case_ids),
        }, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'用例ID清单: {ids_file}（新增 {len(created_ids)} + 修改 {len(updated_ids)} = {len(case_ids)} 条）', file=sys.stderr)
    else:
        print('警告: 未从响应中解析到用例ID，无法自动关联需求', file=sys.stderr)

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
