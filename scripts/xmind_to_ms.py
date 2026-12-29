#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""XMind 测试用例文档 → Mega(MS) 导入格式转换器

在“编写完用例”后，把 test-docs/ 下的 XMind 用例文档解析为 MS 导入格式，
供 ms_case_import.py 上传。以 XMind 为最终版本：即使用户直接在 XMind 里
修改用例，上传内容也以 XMind 为准。

XMind 结构（generate_xmind.py 生成，也兼容用户在 XMind 中手工调整）：
  根节点（版本/需求名占位标签，不作为模块）
    └── 模块（最多8层；一个节点即一层模块，节点内全部文字原样作为
              模块名，含 / 等任意字符也不拆分、不解读）
          └── tc-P1: 用例标题
                ├── id: 平台用例ID（仅“修改”用例携带）
                ├── pc: 前置条件（非必填）
                ├── 步骤1
                │     ├── 预期结果1（单预期时单节点）
                │     └── 预期结果2（多预期时并列子节点，解析时换行合并）
                ├── 步骤2
                │     └── 预期结果
                ├── rc: 备注（非必填）
                └── tag:标签1,标签2（非必填）

输出字段：id / caseId / changeType / level / module / title / precondition / steps / expected / remark / tags
与 convert_format.py（JSON→MS）保持一致；语义前缀统一由 case_fields 幂等剥离。
caseId 非空→changeType=修改（上传走 update），否则新增（上传走 add）。

依赖：无额外依赖（复用 xmind_to_md 的 XMind 解析，兼容 content.json / content.xml）

用法: python scripts/xmind_to_ms.py <xmind路径> <输出json路径>
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from case_fields import (  # noqa: E402
    PREFIX_PC,
    PREFIX_RC,
    PREFIX_TAG,
    PREFIX_TC,
    PREFIX_ID,
    convert_priority,
    extract_priority,
    has_prefix,
    is_case_title,
    split_tags,
    strip_num,
    strip_prefix,
)
from xmind_to_md import parse_xmind  # noqa: E402

# 无优先级后缀（tc:）时的默认优先级，与 convert_format.py 处理缺失“优先级”一致
_DEFAULT_PRIORITY = 'P2'


def _build_case(tc_node: dict, module_path: list) -> dict:
    """把一个 tc 用例节点解析为 MS 导入格式（id 稍后统一编号）"""
    full_title = tc_node.get('title', '')

    precondition = ''
    remark = ''
    tags = []
    steps = []
    expected = []
    case_id = ''

    for child in tc_node.get('children', []):
        child_title = child.get('title', '')
        if not child_title:
            continue
        if has_prefix(child_title, PREFIX_PC):
            precondition = strip_prefix(child_title, PREFIX_PC)
        elif has_prefix(child_title, PREFIX_RC):
            remark = strip_prefix(child_title, PREFIX_RC)
        elif has_prefix(child_title, PREFIX_TAG):
            tags = split_tags(child_title)
        elif has_prefix(child_title, PREFIX_ID):
            case_id = strip_prefix(child_title, PREFIX_ID)
        else:
            # 普通子节点视为步骤，其子节点为对应预期结果；
            # 并列多个预期子节点时按顺序用换行合并，不丢失校验点
            steps.append(strip_num(child_title))
            kids = child.get('children', [])
            expected.append('\n'.join(
                strip_num(k.get('title', '')) for k in kids if k.get('title', '')
            ))

    priority = extract_priority(full_title) or _DEFAULT_PRIORITY
    return {
        'level': convert_priority(priority),
        'module': list(module_path),
        'title': strip_prefix(full_title, PREFIX_TC),
        'precondition': precondition,
        'steps': steps,
        'expected': expected,
        'remark': remark,
        'tags': tags,
        'caseId': case_id,
    }


def _walk(node: dict, module_path: list, cases: list):
    """深度优先遍历：tc 节点收集为用例，其余节点视为模块继续下钻"""
    title = node.get('title', '')
    if is_case_title(title):
        case = _build_case(node, module_path)
        if case['title']:
            cases.append(case)
        else:
            print(
                f'warning: 跳过空标题用例节点（module={"/".join(module_path)}）',
                file=sys.stderr,
            )
        return

    # 模块节点：空标题不占层级，避免产生 "A//B" 这类路径
    next_path = module_path + [title] if title else module_path
    for child in node.get('children', []):
        _walk(child, next_path, cases)


def xmind_to_cases(xmind_path: str) -> list:
    """解析 XMind 用例文档，返回带顺序编号 id 的 MS 导入格式用例列表"""
    tree = parse_xmind(xmind_path)

    collected = []
    # 根节点为版本/需求名占位标签，不计入模块路径，从其子节点开始遍历；
    # 每个节点即一层模块，节点内文字（含 / 等任意字符）原样作为模块名
    for child in tree.get('children', []):
        _walk(child, [], collected)

    results = []
    for i, case in enumerate(collected, 1):
        case_id = case.get('caseId', '')
        results.append({
            'id': f'TC{i:03d}',
            'caseId': case_id,
            'changeType': '修改' if case_id else '新增',
            'level': case['level'],
            'module': case['module'],
            'title': case['title'],
            'precondition': case['precondition'],
            'steps': case['steps'],
            'expected': case['expected'],
            'remark': case['remark'],
            'tags': case['tags'],
        })
    return results


def main():
    parser = argparse.ArgumentParser(
        description='XMind 测试用例文档 → Mega(MS) 导入格式'
    )
    parser.add_argument('xmind', help='XMind 用例文件路径')
    parser.add_argument('output', help='输出 MS 导入格式 JSON 路径')
    args = parser.parse_args()

    xmind_path = Path(args.xmind)
    if not xmind_path.exists():
        print(f'错误：文件不存在 - {args.xmind}', file=sys.stderr)
        sys.exit(1)

    results = xmind_to_cases(str(xmind_path))

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    print(f'已解析 {len(results)} 条用例 -> {out_path}')


if __name__ == '__main__':
    main()
