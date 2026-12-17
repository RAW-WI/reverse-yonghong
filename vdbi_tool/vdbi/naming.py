"""资源目录命名 + 冲突避让（11.0 资源部署包）。

用户要求（2026-12-17）：
    - 默认页面路径以 ``外部导入/<环境>/<指标所属板块>/<指标名称>_<yyyymmdd>`` 开头；
      ``<环境>`` 固定为 ``本地``（10.2 vividimeDesktop / 本地服务）或 ``工厂``（11.0 平台）；
    - 生成的页面路径**不能与已有路径冲突**（否则导入会覆盖之前做好的页面）。

实现：
    1. ``default_resource_folder(spec, ..., profile=)`` —— 生成默认 folder（含环境层）；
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

ENV_LOCAL = "本地"      # 10.2（本地 vividimeDesktop / 本地服务）
ENV_FACTORY = "工厂"    # 11.0（长安工厂平台）
ENVS = (ENV_LOCAL, ENV_FACTORY)

_ENV_ALIASES = {
    "local": ENV_LOCAL,
    "本地": ENV_LOCAL,
    "10": ENV_LOCAL,
    "10.2": ENV_LOCAL,
    "factory": ENV_FACTORY,
    "工厂": ENV_FACTORY,
    "11": ENV_FACTORY,
    "11.0": ENV_FACTORY,
}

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


def normalize_env(value):
    """规范化执行环境：``本地`` / ``工厂``；空 → None，未知值抛 ValueError。"""
    if value is None or str(value).strip() == "":
        return None
    key = str(value).strip().lower()
    if key not in _ENV_ALIASES:
        raise ValueError("未知执行环境 %r：只支持 本地 / 工厂（别名 local / factory / 10 / 11）" % (value,))
    return _ENV_ALIASES[key]


def env_for_profile(profile):
    """构建 profile → 执行环境：10 / 10.2 → 本地，11 / 11.0 → 工厂。"""
    if profile is None or str(profile).strip() == "":
        return None
    return normalize_env(profile)


def environment(spec=None, profile=None):
    """环境目录名：spec['env'] 优先，其次 profile 推导，最后默认 本地。"""
    spec_env = normalize_env((spec or {}).get("env"))
    prof_env = env_for_profile(profile)
    if spec_env and prof_env and spec_env != prof_env:
        raise ValueError(
            "环境不匹配：spec.env=%s，但目标构建环境是 %s（10.2 用 本地，11.0 用 工厂）" % (spec_env, prof_env)
        )
    return spec_env or prof_env or ENV_LOCAL


def env_prefix(folder, env):
    """保证 resource_folder 位于 ``外部导入/<env>/`` 下。

    旧写法 ``外部导入/<板块>/<指标>_<日期>``（没有环境段）会自动补上 ``<env>/``；
    写成了另一个环境（例如 本地 构建却写 ``外部导入/工厂/…``）或不在 ``外部导入``
    之下则抛 ValueError —— 环境目录是固定规则，不允许混放。
    """
    f = _clean(folder)
    parts = f.split("/") if f else []
    if not parts or parts[0] != EXTERNAL_ROOT:
        raise ValueError(
            "resource_folder 必须位于 %s/%s/ 下（固定规则：%s/%s/<板块>/<指标>_<yyyymmdd>），现在是 %r"
            % (EXTERNAL_ROOT, env, EXTERNAL_ROOT, env, folder)
        )
    if len(parts) >= 2 and parts[1] in ENVS:
        if parts[1] != env:
            raise ValueError(
                "resource_folder 属于「%s」环境目录，但当前构建环境是「%s」：%r（固定规则：10.2→本地，11.0→工厂）"
                % (parts[1], env, folder)
            )
        return f
    rest = "/".join(parts[1:])
    return "%s/%s/%s" % (EXTERNAL_ROOT, env, rest) if rest else "%s/%s" % (EXTERNAL_ROOT, env)


def default_resource_folder(spec, today=None, env=None, profile=None):
    """返回默认 resource_folder：``外部导入/<环境>/<板块>/<指标名称>_<yyyymmdd>``。"""
    spec = spec or {}
    env = normalize_env(env) or environment(spec, profile)
    board = _clean(spec.get("board") or spec.get("指标所属板块") or spec.get("sector")) or DEFAULT_BOARD
    indicator = _clean(spec.get("indicator") or spec.get("指标名称") or spec.get("name")) or "未命名"
    stamp = _clean(today) or time.strftime("%Y%m%d")
    return "%s/%s/%s/%s_%s" % (EXTERNAL_ROOT, env, board, indicator, stamp)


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


def resolve(folder, rs, page_name, spec=None, known=None, profile=None):
    """返回 (resource_folder, page_path)。folder 为空走默认命名；否则检查/补齐环境段。"""
    env = environment(spec, profile)
    if not _clean(folder):
        folder = default_resource_folder(spec, env=env)
    else:
        folder = env_prefix(folder, env)
    folder = unique_folder(folder, rs, page_name, known=known)
    return folder, "%s/%s/%s" % (_clean(rs), folder, page_name)
