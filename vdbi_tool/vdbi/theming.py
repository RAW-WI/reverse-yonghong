"""项目默认主题：仓库根目录的 theme.json 是唯一的主题配置入口。

theme.json 例子::

    {
      "name": "新动力可视化项目",
      "local":   {"themeId": "SYSTEM_CLASSIC_BLUE", "themeFile": "themes/Classic Blue.thm"},
      "factory": {"themeId": "custom_4D9370CF-...", "themePath": "custom/新动力可视化项目",
                  "themeFile": "themes/新动力可视化项目.theme"}
    }

* ``local`` 用于 10.2（``build`` / ``build_page``），``factory`` 用于 11.0（``build11``）。
* 每一节可以写成字符串：local → themeId；factory → themePath。
* ``themeFile`` 相对 theme.json 所在目录（也支持绝对路径）。
  - 10.2：.thm（zlib 压缩的 theme 条目）；
  - 11.0：Theme-17408 主题资产原始字节。
* 查找顺序：环境变量 ``VDBI_THEME_CONFIG`` → 从 ``start``（默认 cwd）向上找 theme.json
  → 仓库根目录 theme.json。
* 显式 ``spec["theme"]`` 仍然优先（旧的按 spec 指定主题的用法不变）。
"""
from __future__ import annotations

import json
import os
import zlib

from . import g5io as G

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
CONFIG_NAME = "theme.json"
ENV_VAR = "VDBI_THEME_CONFIG"


def config_path(start=None):
    """Locate the project theme config; None when the project has none."""
    env = os.environ.get(ENV_VAR)
    if env:
        return os.path.abspath(env) if os.path.isfile(env) else None
    d = os.path.abspath(start or os.getcwd())
    if os.path.isfile(d):
        d = os.path.dirname(d)
    while True:
        p = os.path.join(d, CONFIG_NAME)
        if os.path.isfile(p):
            return p
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    p = os.path.join(REPO_ROOT, CONFIG_NAME)
    return p if os.path.isfile(p) else None


def load(start=None):
    p = config_path(start)
    if not p:
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f) or {}


def _file(rel, path):
    if not rel:
        return None
    if not os.path.isabs(rel):
        rel = os.path.join(os.path.dirname(os.path.abspath(path)), rel)
    return os.path.normpath(rel)


def local_theme(start=None):
    """10.2 theme section: {"themeId": str, "themePath": str|None, "themeFile": abs|None}."""
    p = config_path(start)
    sec = (load(start) or {}).get("local") or {}
    if isinstance(sec, str):
        sec = {"themeId": sec}
    return {
        "themeId": sec.get("themeId") or sec.get("id") or "SYSTEM_CLASSIC_BLUE",
        "themePath": sec.get("themePath") or sec.get("path") or "",
        "themeFile": _file(sec.get("themeFile") or sec.get("file"), p) if p else None,
    }


def factory_theme(start=None):
    """11.0 theme section: {"themeId": str, "themePath": str, "themeFile": abs|None}."""
    p = config_path(start)
    sec = (load(start) or {}).get("factory") or {}
    if isinstance(sec, str):
        sec = {"themePath": sec}
    return {
        "themeId": sec.get("themeId") or sec.get("id") or "",
        "themePath": sec.get("themePath") or sec.get("path") or "",
        "themeFile": _file(sec.get("themeFile") or sec.get("file"), p) if p else None,
    }


def _read_theme_entries(theme_file):
    raw = open(theme_file, "rb").read()
    try:
        raw = zlib.decompress(raw)
    except zlib.error:
        pass
    return G.parse_data(raw)


def apply_local_theme(page, theme_id=None, theme_path=None, theme_file=None, start=None):
    """把 10.2 主题写进页面：themeId + uniqueTheme（.thm 同键覆盖）+ ref。

    返回页面实际使用的 themeId。
    """
    info = local_theme(start)
    tid = theme_id or info.get("themeId") or "SYSTEM_CLASSIC_BLUE"
    tf = theme_file or info.get("themeFile")
    tp = theme_path or info.get("themePath") or ""
    if not tf and tid == info.get("themeId"):
        tf = info.get("themeFile")
    if tf and os.path.isfile(tf):
        try:
            thm = dict(_read_theme_entries(tf))
        except Exception:
            thm = None
        if thm:
            props = thm.get("props")
            if props is not None:
                pid = G.val(G.get(props, "id"))
                if pid:
                    tid = pid
            ut = G.get(page, "uniqueTheme")
            if ut is not None and ut[0] == "info":
                for k, _v in list(ut[2]):
                    if k in thm and k not in ("props", "version"):
                        G.set_(ut, k, thm[k])
                if tp:
                    G.set_(ut, "ref", G.ASSETREF(17408, tp, tid))
                elif G.get(ut, "ref") is not None:
                    G.remove(ut, "ref")
    G.set_(page, "themeId", G.S(tid))
    return tid


def describe(start=None):
    """Small human-readable summary for CLI / errors."""
    p = config_path(start)
    cfg = load(start)
    return {"config": p, "name": cfg.get("name") or "",
            "local": local_theme(start), "factory": factory_theme(start)}
