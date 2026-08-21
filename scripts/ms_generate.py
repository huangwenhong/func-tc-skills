#!/usr/bin/env python3
import copy
import json
import re
import sys
import urllib.request
from pathlib import Path

USAGE = '''
用法:
  ms_generate.py functional-cases <projectId> <moduleId> <templateId> <requirement-file>
  ms_generate.py api-import <projectId> <moduleId> <openapi-file-or-url>
'''


_SPEC_CACHE = {}


def set_spec_cache(spec: dict):
    _SPEC_CACHE.clear()
    _SPEC_CACHE.update(spec)


def resolve_ref(ref_str: str):
    if not ref_str.startswith('#/'):
        return {}
    parts = ref_str[2:].split('/')
    node = _SPEC_CACHE
    for part in parts:
        part = part.replace('~1', '/').replace('~0', '~')
        if isinstance(node, dict):
            node = node.get(part, {})
        else:
            return {}
    return node if isinstance(node, dict) else {}


def resolve_schema(schema, visited=None):
    if not isinstance(schema, dict):
        return schema
    if visited is None:
        visited = set()
    if '$ref' in schema:
        ref_str = schema['$ref']
        if ref_str in visited:
            return {}
        visited.add(ref_str)
        return resolve_schema(resolve_ref(ref_str), visited)
    result = {}
    for k, v in schema.items():
        if k == 'properties' and isinstance(v, dict):
            result[k] = {pk: resolve_schema(pv, visited) for pk, pv in v.items()}
        elif k == 'items' and isinstance(v, dict):
            result[k] = resolve_schema(v, visited)
        elif k == 'additionalProperties' and isinstance(v, dict):
            result[k] = resolve_schema(v, visited)
        else:
            result[k] = v
    return result


def load_text(path: str) -> str:
    p = Path(path)
    if p.exists():
        return p.read_text(encoding='utf-8')
    if path.startswith('http://') or path.startswith('https://'):
        with urllib.request.urlopen(path, timeout=30) as r:
            return r.read().decode('utf-8', errors='replace')
    raise FileNotFoundError(path)


def parse_requirement_doc(text: str):
    """Parse requirement doc by sections and numbered items.
    Returns: {feature, entry, sections: [{name, items: [{name, desc}]}]}
    """
    lines = [x.strip() for x in text.splitlines()]
    feature = ''
    entry = ''
    sections = []
    current_section = None
    current_item = None

    for line in lines:
        if not line:
            continue

        if not feature:
            feature = line.rstrip('：:')
            continue

        if '入口' in line and not line[0].isdigit():
            m = re.search(r'入口[：:]\s*(.+)', line)
            if not m:
                # entry might be on next line
                continue
            entry = m.group(1).strip().rstrip('：:')
            continue

        # Section header without numbering
        section_match = re.match(r'^([^0-9].*?)[：:]\s*$', line)
        if section_match and len(line) < 15:
            name = section_match.group(1).strip()
            if name not in ('入口',):
                current_section = {'name': name, 'items': []}
                sections.append(current_section)
                current_item = None
                continue

        # Numbered field item: "1. 客户名称：为输入框，..."
        numbered = re.match(r'^(\d+)[\.、）)\s]+(.+)', line)
        if numbered:
            content = numbered.group(2)
            # Try to split field name from description
            field_desc = re.split(r'[：:，,]', content, maxsplit=1)
            field_name = field_desc[0].strip()
            field_detail = field_desc[1].strip() if len(field_desc) > 1 else ''
            current_item = {'name': field_name, 'desc': field_detail or content}
            # Determine which section this belongs to
            if current_section:
                current_section['items'].append(current_item)
            else:
                # Auto-create section if none exists
                current_section = {'name': '', 'items': [current_item]}
                sections.append(current_section)
            continue

        # Continuation line (additional detail for current item)
        if current_item and len(line) > 10:
            current_item['desc'] += line
            continue

    # Determine entry from first "入口" mention
    if not entry:
        for sec in sections:
            for item in sec['items']:
                if '入口' in item.get('name', '') or '入口' in item.get('desc', ''):
                    m = re.search(r'(.+?-.+?-.+?)(?:$|[\s,，])', item.get('desc', '') + item.get('name', ''))
                    if m:
                        entry = m.group(1)
                        break
            if entry:
                break

    return {'feature': feature, 'entry': entry, 'sections': sections}


def build_case_name(feature: str, section: str, field: str, case_type: str):
    """客户运距设置-筛选条件-客户名称-校验"""
    parts = [feature, section, field, case_type]
    name = '-'.join(p for p in parts if p)
    return name[:255]


def infer_field_type(desc: str):
    """Infer the UI field type from description text."""
    d = desc.lower()
    if '数字输入框' in d or '数字输入' in d:
        return 'number'
    if '下拉框' in d or '下拉' in d or '点选' in d:
        return 'dropdown'
    if '输入框' in d:
        return 'text'
    if '按钮' in d:
        return 'button'
    return 'display'


def build_steps_from_desc(feature: str, entry: str, section: str, field: str, desc: str, case_type: int) -> list:
    """Generate detailed UI steps from requirement description."""

    def step(num, d, r):
        return {"num": num, "desc": d, "result": r}

    field_type = infer_field_type(desc)
    steps = []

    # Step 0: Navigate to page
    nav_path = entry or f'{feature}页面'
    steps.append(step(0, f'进入{nav_path}', '页面布局合理正常'))

    if case_type == 1:  # 主流程 / 校验
        # Step 1: Check field existence
        if field_type != 'display':
            default_state = '默认为空' if field_type in ('text', 'number') else '默认展示'
            steps.append(step(len(steps), f'查看{field}字段', f'为{field_type_to_label(field_type)}，{default_state}'))

        # Step 2+: Parse description into action steps
        action_steps = _parse_desc_to_actions(field, field_type, desc)
        steps.extend(action_steps)

    elif case_type == 2:  # 异常场景
        if field_type == 'number':
            steps.append(step(len(steps), f'在{field}输入非数字字符', '系统给出格式校验提示，不允许输入或提交'))
            steps.append(step(len(steps), f'清空{field}必填项', '系统提示该字段为必填'))
        elif field_type == 'dropdown':
            steps.append(step(len(steps), f'在{field}输入不存在的值', '下拉框无匹配结果'))
        elif field_type == 'text':
            steps.append(step(len(steps), f'在{field}输入超长内容', '系统给出长度限制提示'))
            steps.append(step(len(steps), f'在{field}输入特殊字符', '系统正确处理特殊字符'))
        elif '搜索' in field or '按钮' in field:
            steps.append(step(len(steps), '不输入任何条件直接点击搜索', '展示全部数据或提示输入条件'))
        elif '重置' in field:
            steps.append(step(len(steps), '修改所有筛选条件后点击重置', '所有条件恢复初始值'))
        elif '排序' in field:
            steps.append(step(len(steps), '列表无数据时检查排序', '页面不报错，正常展示空列表'))
        elif '合并单元格' in field or '合并' in desc:
            steps.append(step(len(steps), f'检查仅有一条{field}记录时', '正常展示，不出现异常空白合并区域'))
        elif '范围' in desc:
            steps.append(step(len(steps), f'在{field}输入超出范围的值', '系统给出范围校验提示'))
        else:
            steps.append(step(len(steps), f'{field}输入异常数据', '系统给出正确拦截或提示'))

    elif case_type == 3:  # 边界场景
        if field_type == 'number':
            if '范围' in desc:
                steps.append(step(len(steps), f'在{field}输入最小值1', '系统正常接受'))
                steps.append(step(len(steps), f'在{field}输入最大值10000', '系统正常接受'))
                steps.append(step(len(steps), f'在{field}输入小数最多1位', '系统正确保留1位小数'))
            else:
                steps.append(step(len(steps), f'在{field}输入超长数字', '系统正确处理'))
                steps.append(step(len(steps), f'在{field}输入0', '系统正确处理零值'))
        elif field_type == 'dropdown':
            steps.append(step(len(steps), f'在{field}输入单个字符', '下拉框正确匹配'))
            steps.append(step(len(steps), f'在{field}下拉列表切换选择', '正确更新选中项'))
        elif field_type == 'text':
            steps.append(step(len(steps), f'在{field}输入单个字符', '系统正确进行模糊匹配'))
            steps.append(step(len(steps), f'在{field}清除已输入内容', '列表恢复初始状态'))
        elif '排序' in field:
            steps.append(step(len(steps), '检查排序切换为Z~A', '列表重新排序'))
            steps.append(step(len(steps), '列表首尾页数据排序检查', '排序规则在分页中保持一致'))
        elif '合并单元格' in field or '合并' in desc:
            steps.append(step(len(steps), f'检查存在大量{field}记录时', '合并单元格展示正常，滚动流畅'))
        elif '范围' in desc:
            steps.append(step(len(steps), f'{field}输入边界值', '边界值正确处理'))
        else:
            steps.append(step(len(steps), f'{field}边界条件测试', '系统行为稳定'))

    # Normalize step numbers
    for i, s in enumerate(steps):
        s['num'] = i
    return steps


def field_type_to_label(ft: str):
    return {'text': '输入框', 'number': '数字输入框', 'dropdown': '输入框（支持下拉点选）', 'button': '按钮', 'display': '展示字段'}.get(ft, '输入框')


def _parse_desc_to_actions(field: str, field_type: str, desc: str) -> list:
    """Parse description text into sequential action-result steps."""
    actions = []
    step_num = 0

    # Generic patterns
    if field_type == 'dropdown':
        actions.append({"num": 0, "desc": f'输入{field}', "result": f'按{field}模糊匹配，匹配到的内容在下拉框中展示'})
        actions.append({"num": 0, "desc": '点选下拉框选项', "result": '进行精确搜索'})
    elif field_type == 'text' and '模糊匹配' in desc:
        actions.append({"num": 0, "desc": f'输入{field}', "result": f'按{field}模糊匹配，匹配到的内容在下拉框中展示'})
        if '点选' in desc:
            actions.append({"num": 0, "desc": '点选下拉框选项', "result": '进行精确搜索'})
    elif field_type == 'number':
        actions.append({"num": 0, "desc": f'输入{field}', "result": '按关键字进行模糊匹配'})
    elif field_type == 'button':
        if '搜索' in field:
            actions.append({"num": 0, "desc": '点击搜索按钮', "result": '列表展示符合筛选条件的客户'})
        elif '重置' in field:
            actions.append({"num": 0, "desc": '修改筛选条件后点击重置', "result": '列表的所有筛选条件恢复初始'})
            actions.append({"num": 0, "desc": '再次点击搜索', "result": '列表展示全部数据'})

    # Data source patterns
    if '取自' in desc:
        source = ''
        m = re.search(r'取自(.+?)(?:的|$)', desc)
        if m:
            source = m.group(1).strip()
            actions.append({"num": 0, "desc": f'验证{field}数据来源', "result": f'数据正确来自{source}'})

    # Merge cell pattern
    if '合并单元格' in desc or '合并' in desc:
        actions.append({"num": 0, "desc": f'检查同客户多条地址时{field}的展示', "result": f'{field}合并单元格展示，无冗余重复'})

    # Sort pattern
    if '排序' in field:
        actions.append({"num": 0, "desc": '查看列表默认排序', "result": '默认按客户名称首字母A~Z排序'})

    # Map/distance pattern
    if '地图' in desc or '经纬度' in desc:
        actions.append({"num": 0, "desc": f'查看{field}', "result": '调用地图服务，根据收货地址经纬度和供应商工厂地址经纬度计算直线距离'})
        actions.append({"num": 0, "desc": f'验证{field}精度', "result": '保留1位小数，单位为km'})

    # Range pattern
    if '范围' in desc:
        m = re.search(r'(\d+)\s*[-]\s*(\d+)', desc.replace(' ', ''))
        if m:
            lo, hi = m.group(1), m.group(2)
            actions.append({"num": 0, "desc": f'验证{field}输入范围', "result": f'输入范围为{lo}-{hi}'})
        if '保留1位小数' in desc or '1位小数' in desc:
            actions.append({"num": 0, "desc": f'验证{field}小数精度', "result": '最多保留1位小数'})
        if '默认' in desc:
            actions.append({"num": 0, "desc": f'检查{field}默认值', "result": f'默认显示为理论距离'})

    # Remove duplicates
    if '无重复' in desc or '去重' in desc:
        actions.append({"num": 0, "desc": f'检查{field}选项', "result": '选项无重复项'})

    # Filter/exclude pattern
    if '去除' in desc:
        actions.append({"num": 0, "desc": f'验证{field}数据过滤', "result": f'已正确去除{desc.split("去除")[1].split("的")[0]}'})

    # If no patterns matched, use generic check
    if not actions:
        actions.append({"num": 0, "desc": f'检查{field}', "result": desc[:80] if desc else '符合预期'})

    for i, a in enumerate(actions):
        a['num'] = i
    return actions


def build_case_variants_for_req(feature: str, entry: str, section: str, field: str, desc: str):
    """Generate 3 case variants for a requirement item."""
    case_types = [
        ('校验', 1),
        ('异常校验', 2),
        ('边界校验', 3),
    ]
    variants = []
    for type_name, case_type in case_types:
        name = build_case_name(feature, section, field, type_name)
        steps = build_steps_from_desc(feature, entry, section, field, desc, case_type)
        variants.append({
            'name': name,
            'steps': steps,
            'case_type': case_type,
        })
    return variants


def build_functional_cases(project_id: str, module_id: str, template_id: str, text: str):
    doc = parse_requirement_doc(text)
    feature = doc['feature'] or '功能'
    entry = doc['entry'] or ''
    out = []
    version_id = get_default_version_id(project_id)

    sections = doc['sections']
    if not sections:
        lines = [x.strip() for x in text.splitlines() if x.strip() and len(x.strip()) >= 4]
        if not lines:
            lines = [text.strip()]
        sections = [{'name': '', 'items': [{'name': l[:40], 'desc': l} for l in lines]}]

    for section in sections:
        section_name = section['name']
        for item in section['items']:
            field = item['name']
            desc = item.get('desc', field)
            priority = infer_priority(desc)
            tags = infer_tags(desc)
            variants = build_case_variants_for_req(feature, entry, section_name, field, desc)
            for v in variants:
                out.append({
                    'projectId': project_id,
                    'templateId': template_id,
                    'versionId': version_id,
                    'moduleId': module_id,
                    'name': v['name'][:255],
                    'caseEditType': 'STEP',
                    'steps': json.dumps(v['steps'], ensure_ascii=False),
                    'prerequisite': build_prerequisite(desc),
                    'remark': f"根据需求自动生成的功能用例，优先级={priority}，类型={v['case_type']}",
                    'aiCreate': True,
                    'customFields': [],
                    'tags': tags,
                })
    return out[:200]


def infer_priority(text: str):
    t = text.lower()
    if any(k in t for k in ['登录', '支付', '权限', '下单', '注册', '核心', 'critical', 'login', 'pay']):
        return 'P0'
    if any(k in t for k in ['查询', '搜索', '导出', '上传', '保存']):
        return 'P1'
    return 'P2'


def infer_tags(text: str):
    tags = []
    mapping = {
        '登录': '登录', '注册': '注册', '支付': '支付', '权限': '权限', '查询': '查询', '搜索': '搜索',
        '导出': '导出', '导入': '导入', '上传': '上传', '下载': '下载', 'api': '接口', '接口': '接口'
    }
    for k, v in mapping.items():
        if k.lower() in text.lower() and v not in tags:
            tags.append(v)
    return tags[:5]


def build_prerequisite(requirement: str) -> str:
    if '登录' in requirement:
        return "用户已注册账号且系统正常运行"
    elif '支付' in requirement or '下单' in requirement:
        return "用户已登录且账户余额充足"
    elif '查询' in requirement or '搜索' in requirement:
        return "系统中存在相关数据"
    else:
        return "系统正常运行"


def get_default_version_id(project_id: str) -> str:
    """获取项目的默认versionId"""
    import os
    
    # 首先尝试从环境变量获取
    env_version_id = os.environ.get('MEGA_DEFAULT_VERSION_ID')
    if env_version_id:
        return env_version_id
    
    # 如果没有环境变量，使用硬编码映射
    version_map = {
        '1163437937827840': '1163437937827887',
        # 可以添加其他项目的映射
    }
    
    version_id = version_map.get(project_id, '')
    if not version_id:
        print(f"警告: 项目 {project_id} 没有默认的 versionId 映射。建议设置 MEGA_DEFAULT_VERSION_ID 环境变量。")
        print(f"警告: 如果未设置环境变量，将返回空字符串，可能导致创建失败。")
        return ''
    
    # 如果使用硬编码值，发出警告
    if project_id == '1163437937827840':
        print(f"警告: 使用硬编码的 versionId (1163437937827887) 对应项目 1163437937827840。")
        print(f"警告: 请确保这是正确的项目 ID，或设置 MEGA_DEFAULT_VERSION_ID 环境变量。")
    
    return version_id


def parse_openapi_source(text: str):
    try:
        return json.loads(text)
    except Exception:
        try:
            import yaml  # type: ignore
            return yaml.safe_load(text)
        except Exception as e:
            raise RuntimeError('无法解析 OpenAPI/Swagger 文档，请提供 JSON 或 YAML') from e


def sample_value(schema_type: str, name: str = ''):
    if schema_type == 'integer':
        return '1'
    if schema_type == 'number':
        return '1'
    if schema_type == 'boolean':
        return 'true'
    if 'id' in name.lower():
        return '1001'
    return 'test'


def json_example_from_schema(schema: dict, depth=0):
    if not isinstance(schema, dict) or depth > 8:
        return None
    resolved = resolve_schema(schema)
    if 'example' in resolved:
        return resolved['example']
    if 'enum' in resolved:
        return resolved['enum'][0]
    t = resolved.get('type')
    if t == 'object':
        props = resolved.get('properties') or {}
        if not props:
            add_props = resolved.get('additionalProperties')
            if isinstance(add_props, dict):
                return {'key': json_example_from_schema(add_props, depth + 1)}
            return {}
        result = {}
        for k, v in props.items():
            val = json_example_from_schema(v, depth + 1)
            result[k] = val if val is not None else sample_value((v or {}).get('type', 'string'), k)
        return result
    if t == 'array':
        item_schema = resolved.get('items') or {}
        item = json_example_from_schema(item_schema, depth + 1)
        return [item] if item is not None else []
    if t == 'integer':
        fmt = resolved.get('format', '')
        return 1 if fmt == 'int64' else 1
    if t == 'number':
        return 1.0
    if t == 'boolean':
        return True
    if t == 'string':
        fmt = resolved.get('format', '')
        if fmt == 'binary':
            return 'file'
        if fmt == 'date':
            return '2026-01-01'
        if fmt == 'date-time':
            return '2026-01-01T00:00:00Z'
        return 'string'
    return 'test'


def build_assertions(success_expected='200'):
    return [
        {
            'enable': True,
            'name': '状态码断言',
            'assertionType': 'RESPONSE_CODE',
            'condition': 'EQUALS',
            'expectedValue': success_expected,
        }
    ]


def build_http_request(method: str, path: str, summary: str, operation: dict):
    body_type = 'NONE'
    json_value = ''
    if 'requestBody' in operation:
        content = operation.get('requestBody', {}).get('content', {})
        if 'application/json' in content:
            body_type = 'JSON'
            raw_schema = content['application/json'].get('schema') or {}
            schema = resolve_schema(raw_schema)
            ex = content['application/json'].get('example')
            if ex is None:
                examples = content['application/json'].get('examples') or {}
                if isinstance(examples, dict) and examples:
                    first = next(iter(examples.values()))
                    ex = first.get('value') if isinstance(first, dict) else None
            if ex is None:
                ex = json_example_from_schema(schema)
            json_value = json.dumps(ex if ex is not None else {}, ensure_ascii=False, indent=2)
        elif 'application/x-www-form-urlencoded' in content:
            body_type = 'WWW_FORM'
        elif 'multipart/form-data' in content:
            body_type = 'FORM_DATA'
        else:
            body_type = 'RAW'
    query = []
    rest = []
    headers = []
    for p in operation.get('parameters', []) or []:
        raw_schema = p.get('schema') or {}
        schema = resolve_schema(raw_schema)
        value = p.get('example')
        if value is None:
            st = schema.get('type', 'string') or 'string'
            if st == 'object':
                ex_obj = json_example_from_schema(schema)
                value = json.dumps(ex_obj, ensure_ascii=False) if ex_obj else '{}'
            elif st == 'array':
                ex_arr = json_example_from_schema(schema)
                value = json.dumps(ex_arr, ensure_ascii=False) if ex_arr else '[]'
            else:
                value = sample_value(st, p.get('name', ''))
        entry = {
            'key': p.get('name', ''),
            'value': str(value),
            'enable': True,
            'description': p.get('description'),
            'paramType': schema.get('type', 'string') or 'string',
            'required': p.get('required', False),
            'minLength': None,
            'maxLength': None,
            'encode': False,
        }
        where = p.get('in')
        if where == 'query':
            query.append(entry)
        elif where == 'path':
            rest.append(entry)
        elif where == 'header':
            headers.append({'key': entry['key'], 'value': entry['value'], 'enable': True, 'description': entry['description']})
    body = {
        'bodyType': body_type,
        'noneBody': {} if body_type == 'NONE' else None,
        'formDataBody': {'formValues': []},
        'wwwFormBody': {'formValues': []},
        'jsonBody': {'enableJsonSchema': body_type == 'JSON', 'jsonValue': json_value, 'jsonSchema': None},
        'xmlBody': {'value': ''},
        'rawBody': {'value': ''},
        'binaryBody': {'description': '', 'file': None},
    }
    return {
        'polymorphicName': 'MsHTTPElement',
        'stepId': '',
        'resourceId': '',
        'projectId': None,
        'name': summary or f'{method.upper()} {path}',
        'enable': True,
        'children': [{
            'polymorphicName': 'MsCommonElement',
            'stepId': None,
            'resourceId': None,
            'projectId': None,
            'name': None,
            'enable': True,
            'children': [],
            'parent': None,
            'csvIds': None,
            'preProcessorConfig': {'enableGlobal': False, 'processors': []},
            'postProcessorConfig': {'enableGlobal': False, 'processors': []},
            'assertionConfig': {'enableGlobal': False, 'assertions': build_assertions('200')},
        }],
        'parent': None,
        'csvIds': None,
        'customizeRequest': False,
        'customizeRequestEnvEnable': False,
        'path': path,
        'method': method.upper(),
        'body': body,
        'headers': headers,
        'rest': rest,
        'query': query,
        'otherConfig': {'connectTimeout': 60000, 'responseTimeout': 60000, 'certificateAlias': '', 'followRedirects': True, 'autoRedirects': False},
        'authConfig': {'authType': 'NONE', 'basicAuth': {'userName': '', 'password': '', 'valid': False}, 'digestAuth': {'userName': '', 'password': '', 'valid': False}, 'httpauthValid': False},
        'moduleId': '',
        'num': None,
        'mockNum': None,
    }


def build_response_example(responses: dict):
    """Generate response body example from OpenAPI responses schema."""
    for code in ['200', '201', 'default']:
        if code not in responses:
            continue
        resp = responses[code] or {}
        content = resp.get('content', {})
        for ct in ['application/json', '*/*']:
            if ct not in content:
                continue
            ct_info = content[ct] or {}
            raw_schema = ct_info.get('schema') or {}
            schema = resolve_schema(raw_schema)
            if schema and schema.get('type'):
                ex = ct_info.get('example')
                if ex is None:
                    examples = ct_info.get('examples') or {}
                    if isinstance(examples, dict) and examples:
                        first = next(iter(examples.values()))
                        ex = first.get('value') if isinstance(first, dict) else None
                if ex is None:
                    ex = json_example_from_schema(schema)
                if ex is not None:
                    return [{
                        'id': None,
                        'statusCode': code,
                        'defaultFlag': True,
                        'name': None,
                        'headers': [],
                        'body': {
                            'bodyType': 'JSON',
                            'jsonBody': {
                                'enableJsonSchema': False,
                                'jsonValue': json.dumps(ex, ensure_ascii=False, indent=2) if not isinstance(ex, str) else ex,
                                'jsonSchema': {'type': 'string', 'properties': {}, 'enable': True},
                            },
                            'xmlBody': {'value': None},
                            'rawBody': {'value': None},
                            'binaryBody': {'sendAsBody': False, 'description': None, 'file': None},
                        },
                    }]
            break
    return build_fallback_response()


def build_fallback_response():
    return [{
        'id': None,
        'statusCode': '200',
        'defaultFlag': True,
        'name': None,
        'headers': [],
        'body': {
            'bodyType': 'JSON',
            'jsonBody': {'enableJsonSchema': False, 'jsonValue': '{ }', 'jsonSchema': {'type': 'string', 'properties': {}, 'enable': True}},
            'xmlBody': {'value': None},
            'rawBody': {'value': None},
            'binaryBody': {'sendAsBody': False, 'description': None, 'file': None},
        },
    }]


build_default_response = build_fallback_response


def set_assertion(request_obj: dict, expected_code: str):
    req = copy.deepcopy(request_obj)
    if req.get('children'):
        child = req['children'][0]
        child['assertionConfig'] = {'enableGlobal': False, 'assertions': build_assertions(expected_code)}
    return req


def build_case_variants_for_api(summary: str, req: dict, has_required: bool, has_params: bool):
    cases = []
    success_req = set_assertion(req, '200')
    cases.append({
        'name': f'{summary[:180]}-成功场景',
        'priority': 'P1',
        'status': 'PROCESSING',
        'request': success_req,
        'aiCreate': True,
    })
    if has_required:
        miss = copy.deepcopy(req)
        for group in ['query', 'rest']:
            for item in miss.get(group, []):
                if item.get('required'):
                    item['value'] = ''
                    break
        miss = set_assertion(miss, '400')
        cases.append({
            'name': f'{summary[:180]}-必填缺失',
            'priority': 'P1',
            'status': 'PROCESSING',
            'request': miss,
            'aiCreate': True,
        })
    if has_params:
        edge = copy.deepcopy(req)
        for group in ['query', 'rest']:
            for item in edge.get(group, []):
                if item.get('paramType') == 'string':
                    item['value'] = 'X' * 128
                    break
        edge = set_assertion(edge, '200')
        cases.append({
            'name': f'{summary[:180]}-边界场景',
            'priority': 'P2',
            'status': 'PROCESSING',
            'request': edge,
            'aiCreate': True,
        })
    return cases


def build_openapi_import(project_id: str, module_id: str, text: str):
    spec = parse_openapi_source(text)
    set_spec_cache(spec)
    defs = []
    cases = []
    for path, path_item in (spec.get('paths') or {}).items():
        if not isinstance(path_item, dict):
            continue
        for method in ['get', 'post', 'put', 'delete', 'patch', 'head', 'options']:
            if method not in path_item:
                continue
            op = path_item[method] or {}
            summary = op.get('summary') or op.get('operationId') or f'{method.upper()} {path}'
            req = build_http_request(method, path, summary, op)
            definition = {
                'projectId': project_id,
                'moduleId': module_id,
                'name': summary[:255],
                'protocol': 'HTTP',
                'method': method.upper(),
                'path': path,
                'status': 'PROCESSING',
                'description': op.get('description') or '',
                'request': req,
                'response': build_response_example(op.get('responses', {})),
            }
            defs.append(definition)
            has_required = any(x.get('required') for x in req.get('query', []) + req.get('rest', []))
            has_params = bool(req.get('query') or req.get('rest'))
            cases.append(build_case_variants_for_api(summary, req, has_required, has_params))
    return {'definitions': defs, 'cases': cases}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) < 2:
        print(USAGE, file=sys.stderr)
        sys.exit(1)
    mode = sys.argv[1]
    if mode == 'functional-cases':
        if len(sys.argv) != 6:
            print(USAGE, file=sys.stderr)
            sys.exit(1)
        project_id, module_id, template_id, req_file = sys.argv[2:6]
        text = load_text(req_file)
        print(json.dumps(build_functional_cases(project_id, module_id, template_id, text), ensure_ascii=False, indent=2))
    elif mode == 'api-import':
        if len(sys.argv) != 5:
            print(USAGE, file=sys.stderr)
            sys.exit(1)
        project_id, module_id, src = sys.argv[2:5]
        text = load_text(src)
        print(json.dumps(build_openapi_import(project_id, module_id, text), ensure_ascii=False, indent=2))
    else:
        print(USAGE, file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()
