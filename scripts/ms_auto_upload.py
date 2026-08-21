#!/usr/bin/env python3
"""Find test case JSON files from tmp/ for upload.

Resolves tmp/ relative to the current working directory (the project
root where the skill is invoked). Checks against .upload_cache.json to
detect already-uploaded files.

Usage:
  # Find the latest un-uploaded file
  python ms_auto_upload.py

  # Find a specific file by name
  python ms_auto_upload.py --file cases_20260602102522.json

  # Mark a file as uploaded (after successful Mega import)
  python ms_auto_upload.py --mark-uploaded cases_20260602102522.json

Exit codes:
  0 — found the requested file (path printed to stdout)
  2 — tmp/ not found, empty, or specific file not found
  3 — (default mode only) all files already uploaded
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# Resolve data paths relative to the current working directory (project root),
# so each project keeps its own tmp/ and upload cache.
PROJECT_DIR = Path.cwd()
TMP_DIR = PROJECT_DIR / 'tmp'
CACHE_FILE = PROJECT_DIR / '.upload_cache.json'

# Pattern: cases_YYYYmmddHHMMSS.json (14-digit timestamp)
CASE_FILE_RE = re.compile(r'^cases_(\d{14})\.json$')


def load_cache() -> dict:
    """Load the upload cache, returning the 'uploaded' dict."""
    if not CACHE_FILE.exists():
        return {}
    try:
        data = json.loads(CACHE_FILE.read_text(encoding='utf-8'))
        return data.get('uploaded', {}) if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_cache(uploaded: dict):
    """Persist the upload cache."""
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(
        json.dumps({'uploaded': uploaded}, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )


def list_case_files() -> list:
    """Return a list of (filename, timestamp_int) sorted newest-first."""
    if not TMP_DIR.is_dir():
        return []
    files = []
    for entry in TMP_DIR.iterdir():
        if entry.is_file():
            m = CASE_FILE_RE.match(entry.name)
            if m:
                files.append((entry.name, int(m.group(1))))
    files.sort(key=lambda x: x[1], reverse=True)  # newest first
    return files


def find_latest_unuploaded() -> Optional[str]:
    """Return the filename of the latest un-uploaded case file, or None."""
    case_files = list_case_files()
    if not case_files:
        return None

    cache = load_cache()

    for filename, _ in case_files:
        if filename not in cache:
            return filename

    return None  # all uploaded


def find_specific_file(filename: str) -> Optional[str]:
    """Check if a specific file exists in tmp/. Returns the filename if found, None otherwise."""
    target = TMP_DIR / filename
    if target.is_file() and CASE_FILE_RE.match(filename):
        return filename
    return None


def mark_uploaded(filename: str):
    """Record a file as uploaded in the cache."""
    cache = load_cache()
    cache[filename] = datetime.now().isoformat(timespec='seconds')
    save_cache(cache)


def main():
    # --- Mark-uploaded mode ---
    if len(sys.argv) >= 3 and sys.argv[1] == '--mark-uploaded':
        filename = sys.argv[2]
        mark_uploaded(filename)
        print(f'已记录上传: {filename}')
        return

    # --- Specific file mode ---
    if len(sys.argv) >= 3 and sys.argv[1] == '--file':
        filename = sys.argv[2]
        if not TMP_DIR.is_dir():
            print(
                f'未找到 tmp/ 目录（查找路径: {TMP_DIR}）\n'
                f'请先生成测试用例。',
            )
            sys.exit(2)

        found = find_specific_file(filename)
        if found is None:
            case_files = list_case_files()
            if not case_files:
                print(
                    f'tmp/ 目录中没有 cases_*.json 文件。\n'
                    f'请先生成测试用例。',
                )
            else:
                available = '\n  '.join(f for f, _ in case_files)
                print(
                    f'未找到文件 "{filename}"。\n'
                    f'tmp/ 中可用的文件:\n  {available}',
                )
            sys.exit(2)

        full_path = TMP_DIR / found
        cache = load_cache()
        if found in cache:
            print(
                f'⚠ 该文件已于 {cache[found]} 上传过。',
                file=sys.stderr,
            )
        print(str(full_path))
        return

    # --- Default: latest un-uploaded mode ---
    if not TMP_DIR.is_dir():
        print(
            f'未找到 tmp/ 目录（查找路径: {TMP_DIR}）\n'
            f'请先生成测试用例。',
        )
        sys.exit(2)

    case_files = list_case_files()
    if not case_files:
        print(
            f'tmp/ 目录中没有 cases_*.json 文件。\n'
            f'请先生成测试用例。',
        )
        sys.exit(2)

    latest = find_latest_unuploaded()
    if latest is None:
        print(
            f'tmp/ 目录中所有 {len(case_files)} 个用例文件均已上传过。\n'
            f'如需重新上传，请指定文件名: python ms_auto_upload.py --file <filename>\n'
            f'或先生成新的用例文件。',
        )
        sys.exit(3)

    full_path = TMP_DIR / latest
    print(str(full_path))


if __name__ == '__main__':
    main()
