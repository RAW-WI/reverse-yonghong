"""Catalogue every shipped page so the knowledge base covers *all* folders.

``kb.py`` aggregates fields; this module aggregates *pages*: for each ``.db``
under ``bihome/dashboard`` it records the folder, canvas size, theme, which
element classes are used, which chart types appear, how many tabs/filters the
page has, and the table styles it references.  The result is

* ``kb/pages.json``     – machine readable catalogue (used by ``cli learn``)
* ``kb/08-页面目录.md`` – human readable, grouped by folder

The point is to answer "which shipped page should I copy for a big-screen /
portal / tabbed report / filter bar?" without opening files one by one.
"""

from __future__ import annotations

import glob
import json
import os
from collections import Counter

from . import g5io as G

HOME = "/Applications/vividimeBI/vividime/bihome/dashboard"

#: folder -> what a page in it is good for
FOLDER_ROLE = {
    "__Industry_case__/__Big_screen__": "大屏（深色、绝对定位、多图表）",
    "__Industry_case__/__Portal_case__": "门户首页（卡片式入口、跳转）",
    "__Industry_case__/__insurance_industry_folder__": "行业报表（多页签、明细+汇总）",
    "__Industry_case__/__Internet_industry__": "行业报表（分析型图表组合）",
    "__Industry_case__/__Public_security_industry__": "大屏（公安/政务）",
    "__Industry_case__/__Power_Industry__": "行业报表（指标卡+趋势）",
    "__typical_function_demonstration_file__": "功能演示（每种能力一份范例）",
    "__Mobile_case_file__": "移动端页面（竖版、单列）",
    "__guide_db__": "引导页",
    "__template_base_file__": "系统模板基底",
    "__template__": "内置模板",
}

ELEMENT_NAME = {
    200: "TextElem",
    201: "PivotElem",
    202: "TableElem",
    206: "ImageElem",
    208: "ChartElem",
    210: "GaugeElem",
    211: "CustomizedElem",
    214: "TabElem",
    225: "GroupContainerElem",
    226: "ReticulationElem",
    227: "ExplodedElem",
    0: "?",
}


_NAMES = None


def element_name(index: int) -> str:
    """Short class name for an element index (from the field KB when available)."""
    global _NAMES
    if _NAMES is None:
        _NAMES = {}
        kb = os.path.join(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__)))), "kb", "fields.json")
        try:
            data = json.load(open(kb, encoding="utf-8"))
            for name, info in data.get("classes", {}).items():
                if isinstance(info, dict) and "index" in info and name.startswith("g5."):
                    _NAMES[info["index"]] = name.rsplit(".", 1)[-1]
        except Exception:
            pass
    return _NAMES.get(index) or ("#%d" % index)


def _folder(path: str) -> str:
    rel = os.path.relpath(path, HOME)
    return os.path.dirname(rel).replace(os.sep, "/")


def _page(path: str):
    from . import build  # local import: build pulls in the template loaders

    path = os.path.abspath(path)
    root = G.INFO(0, G.decode_db(open(path, "rb").read()))
    meta = {
        "path": path,
        "name": G.val(G.get(root, "ver")) and None,  # placeholder, set below
    }
    meta["name"] = os.path.splitext(os.path.basename(path))[0]
    size = G.get(root, "usize")
    meta["size"] = list(G.val(size)) if size is not None and size[0] == "dim" else None
    meta["theme"] = G.val(G.get(root, "themeId")) if G.get(root, "themeId") else None
    meta["layoutType"] = G.val(G.get(root, "layoutType")) if G.get(root, "layoutType") else None
    meta["device"] = G.val(G.get(root, "deviceType")) if G.get(root, "deviceType") else None
    meta["folder"] = _folder(path)
    meta["role"] = FOLDER_ROLE.get(meta["folder"], "")

    elems = G.map_dict(G.get(root, "elems")) or {}
    counts = Counter()
    charts = Counter()
    for _name, element in elems.items():
        if element[0] != "info":
            continue
        counts[element_name(element[1])] += 1
        if element[1] != 208:
            continue
        model = G.get(element, "model")
        qinfos = G.get(model, "qinfos")
        if not qinfos or not qinfos[1]:
            continue
        for qi in qinfos[1]:
            mtype = G.get(qi, "mtype")
            if mtype is not None:
                charts[G.val(mtype)] += 1
    meta["elements"] = dict(counts)
    meta["charts"] = {str(k): v for k, v in charts.items()}
    meta["tabs"] = counts.get("TabElem", 0)
    meta["elements"] = dict(counts)
    meta["styles"] = sorted({
        G.val(G.get(G.get(element, "model"), "styleId"))
        for element in elems.values()
        if element[0] == "info" and G.get(G.get(element, "model"), "styleId") is not None
    })
    return meta


def collect(home: str = HOME) -> list:
    pages = []
    for path in sorted(glob.glob(os.path.join(home, "**", "*.db"), recursive=True)):
        if "/__component__/" in path:
            continue
        try:
            pages.append(_page(path))
        except Exception as error:  # a page we cannot parse is still information
            pages.append({
                "path": path,
                "name": os.path.splitext(os.path.basename(path))[0],
                "folder": _folder(path),
                "role": FOLDER_ROLE.get(_folder(path), ""),
                "error": str(error)[:120],
            })
    return pages


def render(pages: list) -> str:
    groups = {}
    for page in pages:
        groups.setdefault(page["folder"], []).append(page)

    lines = ["# 页面目录（按文件夹分类）", ""]
    lines.append("每个页面都标注了「能学到什么」：画布尺寸、主题、元素构成、图表类型。")
    lines.append("想复刻某类页面时先在这里找同类范例，再用 `python3 -m vdbi.cli inspect <路径>` 看细节。")
    lines.append("")
    for folder in sorted(groups, key=lambda f: (-len(groups[f]), f)):
        items = sorted(groups[folder], key=lambda p: p["name"])
        role = items[0].get("role") or ""
        lines.append("## %s（%d 个页面）" % (folder or "<根>", len(items)))
        if role:
            lines.append("")
            lines.append("*用途*：%s" % role)
        lines.append("")
        for page in items:
            if page.get("error"):
                lines.append("- `%s` —— 解析失败：%s" % (page["name"], page["error"]))
                continue
            parts = []
            if page.get("size"):
                parts.append("%d×%d" % (page["size"][0], page["size"][1]))
            if page.get("theme"):
                parts.append("主题 %s" % page["theme"])
            if page.get("elements"):
                parts.append("元素 " + "、".join(
                    "%s×%d" % (k, v) for k, v in sorted(page["elements"].items(), key=lambda kv: -kv[1])))
            if page.get("charts"):
                parts.append("图表 " + "、".join(
                    "%s×%d" % (k, v) for k, v in sorted(page["charts"].items(), key=lambda kv: -kv[1])))
            lines.append("- `%s` —— %s" % (page["name"], "；".join(parts)))
        lines.append("")
    return "\n".join(lines)


def main(home: str = HOME, out_dir: str | None = None):
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))), "kb")
    os.makedirs(out_dir, exist_ok=True)
    pages = collect(home)
    json.dump(pages, open(os.path.join(out_dir, "pages.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    open(os.path.join(out_dir, "08-页面目录.md"), "w", encoding="utf-8").write(render(pages))
    return {"pages": len(pages), "folders": len({p["folder"] for p in pages}), "out": out_dir}


if __name__ == "__main__":
    print(main())
