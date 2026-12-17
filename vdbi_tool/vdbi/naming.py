"""资源目录命名 + 冲突避让（11.0 资源部署包）。

用户要求（2026-12-17）：
    - 默认页面路径以 ``外部导入/<指标所属板块>/<指标名称>_<yyyymmdd>`` 开头；
    - 生成的页面路径**不能与已有路径冲突**（否则导入会覆盖之前做好的页面）。

实现：
    1. ``default_resource_folder(spec)`` —— 生成默认 folder；
    2. ``known_paths()`` —— 扫仓库里所有 jar（``Dashboard-16640-<path>`` /
       ``Query-16897-<path>`` 条目）与 ``manifest.json``，得到外部已占用的路径；
    3. ``unique_folder(folder, rs, page_name)`` —— 若 ``rs/folder/page_name`` 已被占用，
       在 folder 末尾追加 ``_2`` / ``_3`` … 直到不冲突；
    4. ``record(page_path, spec)`` —— 把我们自己生成的路径写进 ledger
       （``vdbi_tool/.generated_paths.json``），重生成同一 spec 时允许复用同一路径
       （改名/改配置后重生成是正常流程，不算冲突）。
"""
from __future__ import annotations

import json
import os
import time
import zipfile

EXTERNAL_ROOT = "外部导入"
DEFAULT_BOARD = "未分类"

_TOOL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(_TOOL_DIR)
LEDGER_PATH = os.environ.get("VDBI_PATH_LEDGER") or os.path.join(_TOOL_DIR, ".generated_paths.json")

_PAGE_PREFIX = "Dashboard-16640-"
_QUERY_PREFIX = "Query-16897-"

# 这些目录不进入扫描（大、与资源路径无关）
_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".idea", ".pytest_cache"}

_known_cache: set | None = None


def _clean(part):
    return str(part or "").strip().replace("\\", "/").strip("/")


def default_resource_folder(spec, today=None):
    """返回默认 resource_folder：``外部导入/<板块>/<指标名称>_<yyyymmdd>``。"""
    spec = spec or {}
    board = _clean(spec.get("board") or spec.get("指标所属板块") or spec.get("sector")) or DEFAULT_BOARD
    indicator = _clean(spec.get("indicator") or spec.get("指标名称") or spec.get("name")) or "未命名"
    stamp = _clean(today) or time.strftime("%Y%m%d")
    return "%s/%s/%s_%s" % (EXTERNAL_ROOT, board, indicator, stamp)


def ledger_path():
    return LEDGER_PATH


def load_ledger():
    try:
        with open(LEDGER_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def record(page_path, spec=None):
    """记下我们自己生成过的路径（重生成同一 spec 不算冲突）。"""
    data = load_ledger()
    data[page_path] = {
        "ts": int(time.time()),
        "name": (spec or {}).get("name"),
        "resource_folder": (spec or {}).get("resource_folder"),
    }
    os.makedirs(os.path.dirname(LEDGER_PATH), exist_ok=True)
    tmp = LEDGER_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, LEDGER_PATH)


def own_paths():
    return set(load_ledger())


def _paths_from_jar(path):
    out = set()
    try:
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.startswith(_PAGE_PREFIX):
                    out.add(name[len(_PAGE_PREFIX):].strip("/"))
                elif name.startswith(_QUERY_PREFIX):
                    out.add(name[len(_QUERY_PREFIX):].strip("/"))
    except Exception:
        pass
    return out


def _paths_from_manifest(path):
    out = set()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return out
    items = data if isinstance(data, list) else (data.get("resources") or data.get("items") or [])
    for item in items:
        if not isinstance(item, dict):
            continue
        p = item.get("path")
        if isinstance(p, str) and p:
            out.add(p.strip("/"))
        for dep in item.get("deps") or []:
            if isinstance(dep, dict) and isinstance(dep.get("target"), str):
                out.add(dep["target"].strip("/"))
    return out


def known_paths(root=None, refresh=False):
    """仓库里外部已占用的资源路径（去掉我们自己 ledger 记过的）。"""
    global _known_cache
    if _known_cache is not None and not refresh and root is None:
        return set(_known_cache)
    root = root or REPO_ROOT
    out = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        for fn in filenames:
            if fn.endswith(".jar"):
                out |= _paths_from_jar(os.path.join(dirpath, fn))
            elif fn == "manifest.json":
                out |= _paths_from_manifest(os.path.join(dirpath, fn))
    out -= own_paths()
    if root == REPO_ROOT:
        _known_cache = out
    return out


def unique_folder(folder, rs, page_name, known=None, limit=200):
    """folder 与 page_name 组合成 ``rs/folder/page_name``，冲突则给 folder 追加 _2/_3…。"""
    folder = _clean(folder)
    if known is None:
        known = known_paths()
    cand = folder
    n = 1
    while ("%s/%s/%s" % (_clean(rs), cand, page_name)) in known and n < limit:
        n += 1
        cand = "%s_%d" % (folder, n)
    return cand


def resolve(folder, rs, page_name, spec=None, known=None):
    """返回 (resource_folder, page_path) ；若 folder 仍为空走默认命名。"""
    if not _clean(folder):
        folder = default_resource_folder(spec)
    folder = unique_folder(folder, rs, page_name, known=known)
    return folder, "%s/%s/%s" % (_clean(rs), folder, page_name)
