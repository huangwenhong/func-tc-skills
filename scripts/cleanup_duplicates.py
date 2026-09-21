#!/usr/bin/env python3
"""Find and delete duplicate test cases in Mega."""
import json, os, sys, urllib.request, subprocess, uuid, time, re
from pathlib import Path

# Load .env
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
PROJECT_ID = '910017670701056'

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

# Step 1: List all cases (paginate)
all_cases = []
page = 1
while True:
    body = {'current': page, 'pageSize': 50, 'projectId': PROJECT_ID, 'organizationId': '100001'}
    r = request_json('POST', '/functional/case/page', body)
    items = (r.get('data') or {}).get('list') or []
    if not items:
        break
    all_cases.extend(items)
    total = (r.get('data') or {}).get('total', 0)
    if len(all_cases) >= total:
        break
    page += 1

print(f"项目中共有 {len(all_cases)} 条用例")

# Step 2: Find duplicates by name
from collections import defaultdict
by_name = defaultdict(list)
for c in all_cases:
    name = c.get('name', '')
    by_name[name].append(c)

duplicates = {name: cases for name, cases in by_name.items() if len(cases) > 1}
print(f"发现 {len(duplicates)} 组重复用例")

if not duplicates:
    print("没有重复用例，无需清理。")
    sys.exit(0)

# Step 3: Show duplicates and ask for confirmation
to_delete = []
for name, cases in duplicates.items():
    # Keep the first one (oldest), delete the rest
    cases.sort(key=lambda x: x.get('createTime', 0))
    keep = cases[0]
    delete = cases[1:]
    print(f"\n  保留: {keep['name']} (ID: {keep['id']}, 创建时间: {keep.get('createTime')})")
    for d in delete:
        print(f"  删除: {d['name']} (ID: {d['id']}, 创建时间: {d.get('createTime')})")
        to_delete.append(d)

print(f"\n共需删除 {len(to_delete)} 条重复用例")

if '--yes' not in sys.argv:
    print("\n添加 --yes 参数执行删除，例如: python cleanup_duplicates.py --yes")
    sys.exit(0)

# Step 4: Delete duplicates
success = 0
fail = 0
for case in to_delete:
    # Use delete API: POST /functional/case/delete with id
    body = {
        'projectId': PROJECT_ID,
        'id': case['id'],
    }
    r = request_json('POST', '/functional/case/delete', body)
    if r.get('code') == 100200:
        success += 1
        print(f"  已删除: {case['name']}")
    else:
        fail += 1
        print(f"  删除失败: {case['name']} - {r.get('message', r)}")

print(f"\n清理完成: 成功删除 {success}, 失败 {fail}")

