#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用例字段规范化工具（generate_xmind / convert_format / xmind_to_ms / xmind_to_md 共享）

XMind 用例节点用语义前缀标记字段类型：

    tc: 用例标题      tc-P1: 带优先级的用例标题
    pc: 前置条件      rc: 备注      tag: 标签
    id: 平台用例ID（仅“修改”用例携带，标记该用例对应平台已有用例）

这些前缀由脚本在生成 XMind 时统一添加，**不属于 JSON 字段值本身**。
本模块提供幂等的剥离与折叠能力，避免上游把前缀写进字段值后叠加成
"pc: pc: xxx" 这类脏数据，也避免多处脚本各自实现导致逻辑漂移。

约定：JSON 中的 `用例标题`/`前置条件`/`备注`/`标签` 一律填纯文本。
"""

import json
import re

# ── XMind 语义前缀 ───────────────────────────────────────────────────────────

PREFIX_TC = 'tc'
PREFIX_PC = 'pc'
PREFIX_RC = 'rc'
PREFIX_TAG = 'tag'
# 平台用例ID 节点前缀：修改用例携带 id:<平台用例ID>，新增用例不带
PREFIX_ID = 'id'

# JSON 字段名 → 对应的 XMind 前缀（含 convert_format 输出的英文别名）
FIELD_PREFIX_MAP = {
    '用例标题': PREFIX_TC,
    '前置条件': PREFIX_PC,
    '备注': PREFIX_RC,
    '标签': PREFIX_TAG,
    'title': PREFIX_TC,
    'precondition': PREFIX_PC,
    'prerequisite': PREFIX_PC,
    'remark': PREFIX_RC,
    'tags': PREFIX_TAG,
    'tag': PREFIX_TAG,
}

# 标签分隔符：中英文逗号、分号、顿号
_TAG_SPLIT_RE = re.compile(r'[,，;；、]')

# tc 前缀允许带优先级后缀：tc: / tc-P1: / tc - p2 ：
_TC_PREFIX_RE = r'tc(?:\s*-\s*p[0-4])?'
_ANY_PREFIX_RE = r'(?:%s|pc|rc|tag|id)' % _TC_PREFIX_RE


def _pattern_for(prefix: str):
    """单个前缀的匹配正则：大小写不敏感，兼容全角冒号与冒号前后空白"""
    if prefix == PREFIX_TC:
        return re.compile(r'^%s\s*[:：]\s*' % _TC_PREFIX_RE, re.IGNORECASE)
    return re.compile(r'^%s\s*[:：]\s*' % re.escape(prefix), re.IGNORECASE)


_ANY_PREFIX_PATTERN = re.compile(r'^%s\s*[:：]\s*' % _ANY_PREFIX_RE, re.IGNORECASE)

# 用例节点识别：tc: / tc-P1:（兼容大小写、全角冒号、"tc - p2" 空格写法）
_TC_NODE_PATTERN = re.compile(r'^%s\s*[:：]' % _TC_PREFIX_RE, re.IGNORECASE)
_TC_PRIORITY_PATTERN = re.compile(r'^tc\s*-\s*p([0-4])\s*[:：]', re.IGNORECASE)


# ── 剥离 ─────────────────────────────────────────────────────────────────────

def strip_prefix(value, prefix: str) -> str:
    """幂等剥离字段值开头的指定语义前缀，返回纯文本。

    >>> strip_prefix('pc: 已登录', 'pc')
    '已登录'
    >>> strip_prefix('pc: pc: 已登录', 'pc')
    '已登录'
    >>> strip_prefix('PC：已登录', 'pc')
    '已登录'
    >>> strip_prefix('已登录', 'pc')
    '已登录'
    """
    text = _to_text(value)
    if not text:
        return ''
    pattern = _pattern_for(prefix)
    while True:
        stripped = pattern.sub('', text, count=1).strip()
        if stripped == text:
            return text
        text = stripped


def normalize_field(case: dict, field: str) -> str:
    """按字段名取其对应前缀并剥离，返回规范化后的纯文本值"""
    text = _to_text(case.get(field) if isinstance(case, dict) else case)
    prefix = FIELD_PREFIX_MAP.get(field)
    return strip_prefix(text, prefix) if prefix else text


def normalize_case(case: dict) -> dict:
    """返回用例副本，其中 用例标题/前置条件/备注/标签 已剥离误写的语义前缀"""
    result = dict(case or {})
    for field in FIELD_PREFIX_MAP:
        if field in result:
            result[field] = normalize_field(result, field)
    return result


def find_bad_prefixes(case: dict) -> list:
    """自检：返回 [(字段名, 误写的前缀)]，用于在写文件前拦截脏数据"""
    problems = []
    for field in FIELD_PREFIX_MAP:
        text = _to_text((case or {}).get(field))
        if not text:
            continue
        matched = _ANY_PREFIX_PATTERN.match(text)
        if matched:
            problems.append((field, matched.group(0).strip()))
    return problems


def has_prefix(value, prefix: str) -> bool:
    """判断文本是否以指定语义前缀开头（大小写与全角冒号兼容）

    >>> has_prefix('pc: 已登录', 'pc')
    True
    >>> has_prefix('1. 点击登录', 'pc')
    False
    """
    return bool(_pattern_for(prefix).match(_to_text(value)))


# ── 折叠（用于回读 XMind，不改变语义标记） ───────────────────────────────────

def dedupe_prefix(title) -> str:
    """折叠标题中重复的语义前缀，无重复则原样返回。

    >>> dedupe_prefix('pc: pc: 已登录')
    'pc: 已登录'
    >>> dedupe_prefix('tag:tag:PC')
    'tag: PC'
    >>> dedupe_prefix('tc-P1: 登录成功')
    'tc-P1: 登录成功'
    >>> dedupe_prefix('普通需求节点')
    '普通需求节点'
    """
    text = _to_text(title)
    if not text:
        return text
    matched = _ANY_PREFIX_PATTERN.match(text)
    if not matched:
        return text

    head = matched.group(0)
    rest = text[matched.end():]
    prefix = re.match(r'[A-Za-z]+', head).group(0).lower()
    body = strip_prefix(rest, prefix)
    if body == rest.strip():
        return text  # 没有重复前缀，保持原样
    return '%s %s' % (head.rstrip(), body) if body else head.rstrip()


# ── 步骤 ─────────────────────────────────────────────────────────────

STEP_ACTION_KEYS = ('操作', '步骤', 'action', 'step', 'desc')
STEP_EXPECTED_KEYS = ('预期', '预期结果', 'expected', 'result')


def step_parts(step):
    """从步骤取 (操作, 预期)，兼容字段别名与直接写成字符串的步骤

    多预期（数组）会被逗号连接为单文本；需逐项保留时改用 expected_items。

    >>> step_parts({'操作': '1. 点击', '预期': '1. 提交成功'})
    ('1. 点击', '1. 提交成功')
    >>> step_parts('点击提交')
    ('点击提交', '')
    """
    if not isinstance(step, dict):
        return _to_text(step), ''
    return _first_value(step, STEP_ACTION_KEYS), _first_value(step, STEP_EXPECTED_KEYS)


def expected_items(step) -> list:
    """取步骤的预期结果列表：单预期返回单元素列表，多预期（数组）逐项返回。

    供 generate_xmind 把多预期渲染为同一操作下并列的预期子节点，
    转换脚本（convert_format / xmind_to_ms）则用换行合并，不丢失校验点。

    >>> expected_items({'操作': '点击保存', '预期': '弹出提示保存成功'})
    ['弹出提示保存成功']
    >>> expected_items({'操作': '点击保存', '预期': ['提示保存成功', '列表新增1条']})
    ['提示保存成功', '列表新增1条']
    >>> expected_items('点击提交')
    []
    """
    if not isinstance(step, dict):
        return []
    for key in STEP_EXPECTED_KEYS:
        value = step.get(key)
        if value:
            if isinstance(value, (list, tuple)):
                return [_to_text(v) for v in value if _to_text(v)]
            text = _to_text(value)
            return [text] if text else []
    return []


def _first_value(obj: dict, keys) -> str:
    """按优先级取第一个非空字段值"""
    for key in keys:
        if obj.get(key):
            return _to_text(obj[key])
    return ''


# ── 标签 ─────────────────────────────────────────────────────────────────────

def split_tags(value) -> list:
    """把标签值转成去重后的字符串数组，兼容数组与多种分隔符的字符串。

    >>> split_tags('tag:PC, 冒烟、回归')
    ['PC', '冒烟', '回归']
    >>> split_tags(['PC', 'PC', '冒烟'])
    ['PC', '冒烟']
    """
    if isinstance(value, (list, tuple, set)):
        items = [_to_text(v) for v in value]
    else:
        items = _TAG_SPLIT_RE.split(strip_prefix(_to_text(value), PREFIX_TAG))

    tags = []
    for item in items:
        tag = strip_prefix(item, PREFIX_TAG)
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def parse_tags(value) -> list:
    """解析标签：兼容数组、逗号分隔字符串、JSON 数组字符串三种写法

    >>> parse_tags('["PC", "冒烟"]')
    ['PC', '冒烟']
    >>> parse_tags('tag:PC,冒烟')
    ['PC', '冒烟']
    """
    if isinstance(value, str) and value.strip().startswith('['):
        try:
            value = json.loads(value)
        except ValueError:
            pass  # 不是合法 JSON，退回按分隔符切分
    return split_tags(value)


# ── 用例节点识别（XMind → 用例） ─────────────────────────────────────────────

def is_case_title(value) -> bool:
    """判断 XMind 节点标题是否为用例节点（tc: / tc-P1: 前缀）

    >>> is_case_title('tc-P1: 登录成功')
    True
    >>> is_case_title('登录模块')
    False
    """
    return bool(_TC_NODE_PATTERN.match(_to_text(value)))


def extract_priority(value) -> str:
    """从 tc-P1: 前缀提取优先级（P1-P4），无优先级后缀时返回 ''

    >>> extract_priority('tc-P1: 登录成功')
    'P1'
    >>> extract_priority('tc: 登录成功')
    ''
    """
    matched = _TC_PRIORITY_PATTERN.match(_to_text(value))
    return 'P%s' % matched.group(1) if matched else ''


# ── 格式转换（JSON→MS 与 XMind→MS 共享） ─────────────────────────────────────

# 本系统优先级 P1-P4 → Mega 优先级 P0-P3
_PRIORITY_TO_LEVEL = {'P1': 'P0', 'P2': 'P1', 'P3': 'P2', 'P4': 'P3'}

# 步骤/预期开头的编号，如 "1. " "2．" "3、"
_STEP_NUM_PATTERN = re.compile(r'^\d+\s*[.．、]\s*')


def convert_priority(priority) -> str:
    """本系统优先级映射为 Mega 优先级：P1→P0, P2→P1, P3→P2, P4→P3；未知回退 P2

    >>> convert_priority('P1')
    'P0'
    >>> convert_priority('')
    'P2'
    """
    return _PRIORITY_TO_LEVEL.get(_to_text(priority).upper(), 'P2')


def strip_num(value) -> str:
    """去掉步骤/预期开头的编号（如 "1. "），返回纯操作文本

    >>> strip_num('1. 点击登录')
    '点击登录'
    >>> strip_num('点击登录')
    '点击登录'
    """
    return _STEP_NUM_PATTERN.sub('', _to_text(value))


def _to_text(value) -> str:
    """None 安全的字符串化，数组按逗号连接"""
    if value is None:
        return ''
    if isinstance(value, (list, tuple, set)):
        value = ','.join(_to_text(v) for v in value)
    return str(value).strip()
