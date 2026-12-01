#!/usr/bin/env python3
"""Convert generate-test-cases JSON to Mega import format.

输出字段：id / caseId / changeType / level / module / title / precondition / steps / expected / remark / tags
语义前缀（tc: pc: rc: tag: id:）由 case_fields 幂等剥离，上游 JSON 应填纯文本。
caseId 取自「平台用例ID」，非空→changeType=修改（上传走 update），否则新增。
若要以 XMind 用例文档为准解析，请改用 xmind_to_ms.py，两者输出格式一致。
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from case_fields import (  # noqa: E402
    PREFIX_ID,
    convert_priority,
    find_bad_prefixes,
    normalize_field,
    parse_tags,
    step_parts,
    strip_num,
    strip_prefix,
)


def module_list(value):
    """模块层级原样保留为数组：一个元素即一层模块，名称不做任何拆分。

    字符串视为单层模块（节点内文字原样，含 / 也不拆）；数组逐层对应。
    """
    if isinstance(value, str):
        v = value.strip()
        return [v] if v else []
    return [str(m).strip() for m in (value or []) if str(m).strip()]


def convert(source_path, output_path):
    data = json.loads(Path(source_path).read_text(encoding='utf-8'))
    results = []
    for i, case in enumerate(data, 1):
        title = normalize_field(case, '用例标题')
        for field, prefix in find_bad_prefixes(case):
            print(f'warning: 第 {i} 条用例「{title}」的「{field}」字段值带了 {prefix} 前缀，已自动剥离',
                  file=sys.stderr)

        parts = [step_parts(s) for s in (case.get('步骤') or [])]
        steps = [strip_num(action) for action, _ in parts]
        expected = [strip_num(exp) for _, exp in parts]
        case_id = strip_prefix(case.get('平台用例ID') or case.get('caseId'), PREFIX_ID)
        results.append({
            'id': f'TC{i:03d}',
            'caseId': case_id,
            'changeType': '修改' if case_id else '新增',
            'level': convert_priority(case.get('优先级', 'P2')),
            'module': module_list(case.get('模块')),
            'title': title,
            'precondition': normalize_field(case, '前置条件'),
            'steps': steps,
            'expected': expected,
            'remark': normalize_field(case, '备注'),
            'tags': parse_tags(case.get('标签')),
        })
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Converted {len(results)} cases -> {output_path}')

if __name__ == '__main__':
    convert(sys.argv[1], sys.argv[2])
