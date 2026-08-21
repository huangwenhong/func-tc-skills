#!/usr/bin/env python3
"""Convert generate-test-cases JSON to Mega import format."""
import json, re, sys
from pathlib import Path

def convert_priority(p):
    """P1->P0, P2->P1, P3->P2, P4->P3"""
    m = {'P1': 'P0', 'P2': 'P1', 'P3': 'P2', 'P4': 'P3'}
    return m.get(p, 'P2')

def strip_num(text):
    """Remove leading numbering like '1. ' or '2. '"""
    return re.sub(r'^\d+\.\s*', '', text.strip())

def convert(source_path, output_path):
    data = json.loads(Path(source_path).read_text(encoding='utf-8'))
    results = []
    for i, case in enumerate(data, 1):
        module = '/'.join(case.get('模块', []))
        title = case.get('用例标题', '')
        level = convert_priority(case.get('优先级', 'P2'))
        precondition = case.get('前置条件', '') or ''
        if precondition.startswith('pc:'):
            precondition = precondition[3:].strip()
        steps_raw = case.get('步骤', [])
        steps = [strip_num(s.get('操作', '')) for s in steps_raw]
        expected = [strip_num(s.get('预期', '')) for s in steps_raw]
        results.append({
            'id': f'TC{i:03d}',
            'level': level,
            'module': module,
            'title': title,
            'precondition': precondition,
            'steps': steps,
            'expected': expected,
        })
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Converted {len(results)} cases -> {output_path}')

if __name__ == '__main__':
    convert(sys.argv[1], sys.argv[2])
