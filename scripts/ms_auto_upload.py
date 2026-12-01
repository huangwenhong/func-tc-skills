#!/usr/bin/env python3
"""Locate test case JSON files for upload (multi-version aware).

Data layout follows the SKILL.md conventions: every version keeps its own
`<version>/docs/tmp/` directory and its own `<version>/.upload_cache.json`
(upload cache isolated per version). The legacy project-root `tmp/` together
with the project-root `.upload_cache.json` is still honored for backward
compatibility.

All data paths are resolved relative to the current working directory (the
project root where the skill is invoked), so each project keeps its own version
directories and upload caches.

Usage:
  # Latest un-uploaded file across ALL version dirs (+ legacy root tmp/)
  python ms_auto_upload.py

  # Restrict scanning to a single version: <version>/docs/tmp/
  python ms_auto_upload.py --version v2.3.6

  # Locate a specific file (bare name searches every version; a path is used
  # as-is). --version narrows the search scope for a bare name.
  python ms_auto_upload.py --file cases_20260602102522.json
  python ms_auto_upload.py --version v2.3.6 --file cases_20260602102522.json

  # Mark a file as uploaded (accepts a bare name or a version path)
  python ms_auto_upload.py --mark-uploaded v2.3.6/docs/tmp/cases_20260602102522.json

Cache-key convention: the BARE filename (`cases_<14-digit timestamp>.json`).
Because the cache is per-version and the timestamp is unique, the bare name is
unambiguous, and it stays compatible with the historical project-root cache
(which also used bare filenames).

Output: when a file is located, its path RELATIVE to the project root is
printed to stdout (e.g. `v2.3.6/docs/tmp/cases_20260602102522.json`), so the
caller can derive the sibling XMind under `<version>/test-docs/`. Human-facing
notes go to stderr.

Exit codes:
  0 — located the requested file (relative path printed to stdout)
  2 — no tmp/ dir found, tmp/ empty, or the specific file was not found
  3 — (default mode only) all files already uploaded
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Windows GBK 控制台兼容：⚠ 等字符无法编码时替换输出，避免 UnicodeEncodeError 中断
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors='replace')
    except (AttributeError, ValueError):
        pass

# Resolve data paths relative to the current working directory (project root),
# so each project keeps its own version dirs and upload caches.
PROJECT_DIR = Path.cwd()
LEGACY_TMP_DIR = PROJECT_DIR / 'tmp'                 # backward-compat root tmp/
LEGACY_CACHE_FILE = PROJECT_DIR / '.upload_cache.json'

# Pattern: cases_YYYYmmddHHMMSS.json (14-digit timestamp)
CASE_FILE_RE = re.compile(r'^cases_(\d{14})\.json$')

# Directory names that are never treated as a version directory.
_SKIP_DIRS = {
    '.git', '.memory', '.idea', '.vscode', '__pycache__',
    'scripts', 'references', 'node_modules', '.venv', 'venv', 'tmp',
}


def _rel_output(path: Path) -> str:
    """Return `path` relative to PROJECT_DIR (POSIX style); else absolute str."""
    try:
        return path.resolve().relative_to(PROJECT_DIR.resolve()).as_posix()
    except (ValueError, OSError):
        return str(path)


def cache_file_for_tmp(tmp_dir: Path) -> Path:
    """Map a tmp/ directory to the `.upload_cache.json` that owns it.

    `<version>/docs/tmp` -> `<version>/.upload_cache.json`   (per SKILL.md)
    legacy root `tmp`    -> project-root `.upload_cache.json`
    """
    if tmp_dir.parent.name == 'docs':
        return tmp_dir.parent.parent / '.upload_cache.json'
    return tmp_dir.parent / '.upload_cache.json'


def discover_tmp_dirs(version: Optional[str] = None) -> List[Path]:
    """Return the tmp/ directories to scan.

    - `version` given: only `<version>/docs/tmp` (it may not exist yet).
    - otherwise: every `<name>/docs/tmp` under the project root (skipping
      non-version dirs), plus the legacy root `tmp/` when present.
    """
    if version:
        return [PROJECT_DIR / version / 'docs' / 'tmp']

    dirs: List[Path] = []
    try:
        entries = sorted(PROJECT_DIR.iterdir())
    except OSError:
        entries = []
    for entry in entries:
        if not entry.is_dir():
            continue
        if entry.name.startswith('.') or entry.name in _SKIP_DIRS:
            continue
        candidate = entry / 'docs' / 'tmp'
        if candidate.is_dir():
            dirs.append(candidate)
    if LEGACY_TMP_DIR.is_dir():
        dirs.append(LEGACY_TMP_DIR)
    return dirs


def load_cache(cache_file: Path) -> Dict[str, str]:
    """Load one upload cache file, returning its 'uploaded' dict."""
    if not cache_file.exists():
        return {}
    try:
        data = json.loads(cache_file.read_text(encoding='utf-8'))
        return data.get('uploaded', {}) if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_cache(cache_file: Path, uploaded: Dict[str, str]):
    """Persist one upload cache file (creating parent dirs as needed)."""
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(
        json.dumps({'uploaded': uploaded}, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )


def _is_uploaded(basename: str, cache: Dict[str, str]) -> bool:
    """Whether `basename` is recorded as uploaded.

    Tolerates legacy caches that may have stored a path instead of a bare name.
    """
    if basename in cache:
        return True
    return any(Path(key).name == basename for key in cache)


def list_case_files(
    tmp_dirs: List[Path],
) -> List[Tuple[Path, int, Dict[str, str]]]:
    """Collect `(file_path, timestamp, cache)` across dirs, newest-first."""
    results: List[Tuple[Path, int, Dict[str, str]]] = []
    for tmp_dir in tmp_dirs:
        if not tmp_dir.is_dir():
            continue
        cache = load_cache(cache_file_for_tmp(tmp_dir))
        for entry in tmp_dir.iterdir():
            if entry.is_file():
                matched = CASE_FILE_RE.match(entry.name)
                if matched:
                    results.append((entry, int(matched.group(1)), cache))
    results.sort(key=lambda item: item[1], reverse=True)  # newest first
    return results


def find_latest_unuploaded(tmp_dirs: List[Path]) -> Optional[Path]:
    """Return the newest case file not yet marked uploaded, or None."""
    for path, _ts, cache in list_case_files(tmp_dirs):
        if not _is_uploaded(path.name, cache):
            return path
    return None


def _has_dir_component(name: str) -> bool:
    """True when `name` carries a directory part (a separator), i.e. not bare."""
    return Path(name).name != name


def find_specific_file(filename: str, tmp_dirs: List[Path]) -> Optional[Path]:
    """Locate a specific file.

    A path form (contains a separator) is resolved against PROJECT_DIR (or used
    as-is when absolute); a bare name is searched across all scanned tmp/ dirs.
    """
    if _has_dir_component(filename):
        candidate = Path(filename)
        if not candidate.is_absolute():
            candidate = PROJECT_DIR / filename
        if candidate.is_file() and CASE_FILE_RE.match(candidate.name):
            return candidate
        return None

    for tmp_dir in tmp_dirs:
        candidate = tmp_dir / filename
        if candidate.is_file():
            return candidate
    return None


def _resolve_cache_for_mark(raw: str, tmp_dirs: List[Path]) -> Path:
    """Pick the cache file that should record `raw`.

    - Path form: derive from the file's own directory.
    - Bare name: the version dir that actually contains it.
    - Otherwise: the legacy project-root cache.
    """
    if _has_dir_component(raw):
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = PROJECT_DIR / raw
        return cache_file_for_tmp(candidate.parent)

    for tmp_dir in tmp_dirs:
        if (tmp_dir / raw).is_file():
            return cache_file_for_tmp(tmp_dir)
    return LEGACY_CACHE_FILE


def mark_uploaded(raw: str, tmp_dirs: List[Path]) -> Tuple[Path, str]:
    """Record a file as uploaded. Returns `(cache_file, key)`."""
    key = Path(raw).name  # unified cache-key convention: bare filename
    cache_file = _resolve_cache_for_mark(raw, tmp_dirs)
    cache = load_cache(cache_file)
    cache[key] = datetime.now().isoformat(timespec='seconds')
    save_cache(cache_file, cache)
    return cache_file, key


def _fail_no_tmp_dir(args) -> None:
    """Print the 'no tmp/ dir' hint and exit(2)."""
    if args.version:
        where = PROJECT_DIR / args.version / 'docs' / 'tmp'
    else:
        where = LEGACY_TMP_DIR
    print(
        f'未找到 tmp/ 目录（查找路径: {where}）\n'
        f'请先生成测试用例。',
    )
    sys.exit(2)


def main():
    parser = argparse.ArgumentParser(
        description='Locate test case JSON files for upload (multi-version aware).',
    )
    parser.add_argument(
        '--mark-uploaded', metavar='PATH',
        help='record PATH as uploaded (bare name or version path)',
    )
    parser.add_argument(
        '--file', metavar='NAME',
        help='locate a specific file (bare name searches all scanned versions)',
    )
    parser.add_argument(
        '--version', metavar='VERSION',
        help='restrict scanning to <version>/docs/tmp/',
    )
    args = parser.parse_args()

    tmp_dirs = discover_tmp_dirs(args.version)

    # --- Mark-uploaded mode (cache is per-version; --version optional) ---
    if args.mark_uploaded:
        cache_file, key = mark_uploaded(args.mark_uploaded, tmp_dirs)
        print(f'已记录上传: {key} → {_rel_output(cache_file)}')
        return

    existing = [d for d in tmp_dirs if d.is_dir()]
    if not existing:
        _fail_no_tmp_dir(args)

    scope = f'版本 {args.version}' if args.version else '所有版本'

    # --- Specific file mode ---
    if args.file:
        found = find_specific_file(args.file, tmp_dirs)
        if found is None:
            all_files = list_case_files(tmp_dirs)
            if not all_files:
                print(
                    f'{scope}的 tmp/ 目录中没有 cases_*.json 文件。\n'
                    f'请先生成测试用例。',
                )
            else:
                available = '\n  '.join(_rel_output(p) for p, _, _ in all_files)
                print(
                    f'未找到文件 "{args.file}"。\n'
                    f'{scope}可用的文件:\n  {available}',
                )
            sys.exit(2)

        cache_file = cache_file_for_tmp(found.parent)
        if _is_uploaded(found.name, load_cache(cache_file)):
            print(
                f'⚠ 该文件已上传过（记录于 {_rel_output(cache_file)}）。',
                file=sys.stderr,
            )
        print(_rel_output(found))
        return

    # --- Default: latest un-uploaded mode ---
    all_files = list_case_files(tmp_dirs)
    if not all_files:
        print(
            f'{scope}的 tmp/ 目录中没有 cases_*.json 文件。\n'
            f'请先生成测试用例。',
        )
        sys.exit(2)

    latest = find_latest_unuploaded(tmp_dirs)
    if latest is None:
        print(
            f'{scope}的 tmp/ 目录中所有 {len(all_files)} 个用例文件均已上传过。\n'
            f'如需重新上传，请指定文件: python ms_auto_upload.py --file <filename>\n'
            f'或先生成新的用例文件。',
        )
        sys.exit(3)

    print(_rel_output(latest))
    print(f'（来自 {_rel_output(latest.parent)}）', file=sys.stderr)


if __name__ == '__main__':
    main()
