"""Scan factory-exported report jars and summarize their page structure.

Usage::

    python3 -m vdbi.factory <root> [--out kb/factory/_scan.json]

Every ``*.jar`` below *root* is opened read-only.  The ``Dashboard-*`` entry
inside it is decoded with :mod:`vdbi.g5io` (which detects the 10.2 / 11.0 wire
profile from the page's ``ver`` entry) and reduced to page-, element-,
reference- and script-level facts that are easy to aggregate.

The scan never fails the whole run because of one broken page: each failure is
recorded with its jar, entry and error message, and the reasons are summarised
in the JSON as well as on stdout.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
import zipfile
from pathlib import Path

from . import g5io as G

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "kb" / "factory" / "_scan.json"

DASHBOARD_PREFIX = "Dashboard-"
QUERY_PREFIX = "Query-"

# Well-known asset types used by AssetRef.type (values observed in 10.2/11.0).
ASSET_KIND = {
    16640: "dashboard",
    16902: "query",
    17408: "theme",
    17920: "table_style",
}

# --------------------------------------------------------------------------- helpers


def _entries(node):
    if node is None or not isinstance(node, tuple):
        return ()
    if node[0] == "info":
        return node[2]
    if node[0] in ("map16", "map22"):
        return node[1]
    return ()


def _get(node, key, default=None):
    for k, v in _entries(node):
        if k == key:
            return v
    return default


def _val(node, default=None):
    if node is None or not isinstance(node, tuple):
        return default
    if node[0] in ("str", "byte", "short", "int", "long", "float", "double", "bool"):
        return node[1]
    return default


def _num(node, default=None):
    v = _val(node)
    if isinstance(v, bool):
        return int(v)
    return v if isinstance(v, (int, float)) else default


def _bool(node, default=None):
    v = _val(node)
    return v if isinstance(v, bool) else default


def _str(node, default=None):
    v = _val(node)
    return v if isinstance(v, str) else default


def _arr(node):
    if node is not None and isinstance(node, tuple) and node[0] == "arr":
        return list(node[1])
    return []


def _first(node):
    items = _arr(node)
    return items[0] if items else None


def _point(node):
    """(x, y) for a Point/Dimension node, else None."""
    if node is None or not isinstance(node, tuple):
        return None
    if node[0] in ("pt", "dim"):
        return [node[1], node[2]]
    return None


def _short(cls):
    return cls.rsplit(".", 1)[-1] if isinstance(cls, str) else cls


def _class_of(node):
    if node is not None and isinstance(node, tuple) and node[0] == "info":
        return G.cname(node[1])
    return None


def _assetref_dict(node):
    if node is not None and isinstance(node, tuple) and node[0] == "assetref":
        d = node[1]
        return {"type": d.get("type"), "path": d.get("path")}
    return None


def _kind_name(type_):
    return ASSET_KIND.get(type_, "asset_%s" % type_)


def _column_of(node):
    """Return (name, view) for a column node (#11 wrapper or #8 leaf)."""
    if node is None or not isinstance(node, tuple) or node[0] != "info":
        return None, None
    inner = _get(node, "col")
    if inner is None or not isinstance(inner, tuple) or inner[0] != "info":
        inner = node
    return _str(_get(inner, "name")), _str(_get(inner, "view"))


def _walk(node, refs, scripts):
    """Collect AssetRefs and non-empty ``script`` strings from a page tree."""
    if not isinstance(node, tuple) or not node:
        return
    kind = node[0]
    if kind == "assetref":
        d = node[1]
        if d.get("type") is not None and d.get("path"):
            refs.add((d["type"], d["path"]))
        return
    if kind == "info":
        entries = node[2]
    elif kind in ("map16", "map22"):
        entries = node[1]
    elif kind == "arr":
        for item in node[1]:
            _walk(item, refs, scripts)
        return
    else:
        return
    for k, v in entries:
        if k == "script" and isinstance(v, tuple) and v[0] == "str" and v[1].strip():
            scripts.append(v[1])
        _walk(v, refs, scripts)


# ------------------------------------------------------------------ element blocks


def _chart_block(model):
    q = _first(_get(model, "qinfos"))
    xcols = _arr(_get(q, "xcols"))
    ycols = _arr(_get(q, "ycols"))
    cinfo = _get(model, "cinfo")
    copt = _get(cinfo, "copt")
    carousel = _get(copt, "carouselOpt")

    dim_names, measure_names, mtypes, mopt_classes, colors = [], [], [], [], []
    for x in xcols:
        name, view = _column_of(_get(x, "col"))
        dim_names.append(view or name)
    for y in ycols:
        sub = _get(y, "subcol")
        name, view = _column_of(_get(sub, "col"))
        measure_names.append(view or name)
        mt = _num(_get(y, "mtype"))
        if mt is not None:
            mtypes.append(mt)
        mopt = _get(y, "mopt")
        cls = _class_of(mopt)
        if cls:
            mopt_classes.append(_short(cls))
        guide = _get(_get(y, "color"), "color")
        for c in _arr(_get(guide, "colors")):
            if isinstance(c, tuple) and c[0] == "int":
                colors.append(c[1])

    legends = _get(cinfo, "legends")
    legend_arr = _arr(_get(cinfo, "legend"))
    legend_visible = bool(_bool(_get(legends, "visible"), False))
    if legend_visible:
        # ``legends.visible`` defaults to true; the actual legend entries live
        # in ``cinfo.legend`` and are empty for charts drawn without a legend.
        legend_visible = bool(legend_arr) and any(
            _bool(_get(_get(pair, "opt"), "visible"), True) for pair in legend_arr
        )

    xt, yt = _get(cinfo, "xtitle"), _get(cinfo, "ytitle")
    x_title = _str(_get(xt, "title"))
    y_title = _str(_get(yt, "title"))
    has_title = bool(
        (_bool(_get(xt, "visible"), False) and x_title)
        or (_bool(_get(yt, "visible"), False) and y_title)
    )

    # ChartModel itself has no ``paged`` key (verified on all 95 factory pages);
    # chart paging is expressed by the carousel option ("轮播分页"), so fall back
    # to it when no explicit paged flag exists.
    paged = _bool(_get(model, "paged"))
    if paged is None:
        paged = bool(_bool(_get(carousel, "showCarousel"), False))

    return {
        "mtype": _num(_get(q, "mtype")),
        "mtypes": mtypes,
        "mopt": mopt_classes[0] if mopt_classes else None,
        "mopt_classes": sorted(set(mopt_classes)),
        "dims": len(xcols),
        "measures": len(ycols),
        "dim_names": dim_names,
        "measure_names": measure_names,
        "colors": colors,
        "colors_hex": ["#%08X" % (c & 0xFFFFFFFF) for c in colors],
        "has_legend": legend_visible,
        "legend_count": len(legend_arr),
        "has_title": has_title,
        "titles": {"x": x_title, "y": y_title},
        "paged": paged,
        "carousel": {
            "show": bool(_bool(_get(carousel, "showCarousel"), False)),
            "interval": _num(_get(carousel, "animationInterval")),
        },
        "interval": _num(_get(model, "interval")),
    }


def _table_block(model):
    q = _first(_get(model, "qinfos"))
    cols = _arr(_get(q, "cols"))
    names = []
    for c in cols:
        name, view = _column_of(_get(c, "col"))
        names.append(view or name)
    return {
        "columns": len(cols),
        "column_names": names,
        "paged": _bool(_get(model, "paged")),
        "rows_per_page": _num(_get(model, "rowsPerPage")),
        "fit_width": _bool(_get(model, "fitWidth")),
        "line_num": _bool(_get(model, "lineNum")),
    }


def _filter_block(model):
    fq = _get(model, "fqinfo")
    src = _assetref_dict(_get(fq, "src"))
    name, view = _column_of(_get(fq, "col"))
    return {
        "src": src,
        "src_type": (src or {}).get("type"),
        "src_kind": _kind_name(src["type"]) if src else None,
        "src_path": (src or {}).get("path"),
        "column": name,
        "column_view": view,
        "src_type_byte": _num(_get(fq, "srcType")),
    }


def _param_block(model):
    pq = _get(model, "pqinfo")
    if pq is None:
        # TextParamModel and friends: a plain input, no query binding.
        return {
            "src": None,
            "src_type": None,
            "src_kind": None,
            "src_path": None,
            "column": None,
            "column_view": None,
            "dtype": _num(_get(model, "dtype")),
            "value": _str(_get(model, "val")),
        }
    src = _assetref_dict(_get(pq, "src"))
    name, view = _column_of(_get(pq, "value"))
    return {
        "src": src,
        "src_type": (src or {}).get("type"),
        "src_kind": _kind_name(src["type"]) if src else None,
        "src_path": (src or {}).get("path"),
        "column": name,
        "column_view": view,
        "label": _str(_get(pq, "label")),
        "src_type_byte": _num(_get(pq, "srcType")),
        "rows": _num(_get(model, "rows")),
        "page": _num(_get(model, "page")),
    }


def _tab_block(model):
    subs = _arr(_get(model, "subs"))
    alias = _arr(_get(model, "alias"))
    titles, labels = [], []
    for i in range(max(len(subs), len(alias))):
        a = _str(alias[i]) if i < len(alias) else None
        # ``subs`` holds the tab captions; ``alias`` overrides them when set.
        s = _str(subs[i]) if i < len(subs) else None
        title = a or s
        titles.append(title)
        labels.append(title if title else "tab_%d" % (i + 1))
    return {
        "count": len(subs),
        "titles": titles,
        "labels": labels,
        "selected": _num(_get(model, "sidx")),
        "carousel": _bool(_get(model, "carousel")),
        "carousel_interval": _num(_get(model, "carInterval")),
        "dir": _num(_get(model, "dir")),
    }


# --------------------------------------------------------------------- page record


def _meta_info(zf):
    """Best-effort page identity from the jar's ``metaInfo`` entry."""
    try:
        meta = G.parse(zf.read("metaInfo"))
    except Exception:
        return {}
    info_map = G.map_dict(_get(meta, "infoMap")) or {}
    info = info_map.get("info")
    if info is None or not isinstance(info, tuple) or info[0] != "info":
        return {}
    return {
        "page_id": _str(_get(info, "id")),
        "name": _str(_get(info, "name")),
        "ver": _str(_get(info, "ver")),
        "device_type": _str(_get(info, "deviceType")),
        "layout_type": _num(_get(info, "layoutType")),
        "size": _point(_get(info, "size")),
        "db": _assetref_dict(_get(info, "db")),
    }


def _element_record(elem, name):
    model = _get(elem, "model")
    cls_full = _class_of(elem)
    model_full = _class_of(model)
    rec = {
        "name": name,
        "class": _short(cls_full),
        "class_full": cls_full,
        "model": model_full,
        "model_short": _short(model_full),
        "pos": _point(_get(model, "pos")),
        "size": _point(_get(model, "size")),
        "visible": _bool(_get(model, "visible")),
    }
    if rec["class"] == "ChartElem" or (model_full and "ChartModel" in model_full):
        rec["chart"] = _chart_block(model)
    if _get(_first(_get(model, "qinfos")), "cols") is not None:
        rec["table"] = _table_block(model)
    if rec["class"] in ("FilterListElem", "CalendarElem"):
        rec["filter"] = _filter_block(model)
    if rec["class"] in ("ListParamElem", "ComboParamElem", "TextParamElem"):
        rec["param"] = _param_block(model)
    if rec["class"] == "TabElem":
        rec["tabs"] = _tab_block(model)
    return rec


def _page_record(node, jar_rel, entry, meta):
    elems_map = G.map_dict(_get(node, "elems")) or {}
    elements = []
    classes = collections.Counter()
    tabs = []
    for name, elem in elems_map.items():
        rec = _element_record(elem, name)
        elements.append(rec)
        classes[rec["class"]] += 1
        if "tabs" in rec:
            tabs.append({"element": name, **rec["tabs"]})

    refs, scripts = set(), []
    _walk(node, refs, scripts)

    filter_area_elems = _get(node, "filterAreaElems")
    part = entry.split("/")
    page_id = meta.get("page_id") or (part[1] if len(part) > 1 else None)
    name = meta.get("name") or part[-1]

    return {
        "jar": jar_rel,
        "entry": entry,
        "name": name,
        "page_id": page_id,
        "ver": _str(_get(node, "ver")),
        "release_ver": _str(_get(node, "releaseVer")),
        "layout_type": _num(_get(node, "layoutType")),
        "device_type": _str(_get(node, "deviceType")),
        "usize": _point(_get(node, "usize")),
        "meta_size": meta.get("size"),
        "filter_area": _num(_get(node, "filterArea")),
        "has_filter_area": _bool(_get(node, "hasFilterArea")),
        "filter_area_elems": len(_arr(filter_area_elems)),
        "commit_type": _num(_get(node, "commitType")),
        "element_count": len(elements),
        "class_counts": dict(sorted(classes.items())),
        "tabs": tabs,
        "tab_count": sum(t["count"] for t in tabs),
        "tab_titles": [label for t in tabs for label in t["labels"]],
        "elements": elements,
        "refs": [
            {"type": t, "path": p, "kind": _kind_name(t)}
            for t, p in sorted(refs, key=lambda x: (x[0], x[1] or ""))
        ],
        "ref_count": len(refs),
        "has_script": bool(scripts),
        "script_count": len(scripts),
        "script_chars": sum(len(s) for s in scripts),
    }


# -------------------------------------------------------------------------- scanner


def _query_type(name):
    """Asset type encoded in a Query-<type>-... jar entry name."""
    for part in name.split("/")[0].split("-")[1:]:
        if part.isdigit():
            return int(part)
    return None


def _jar_entries(names):
    dashboards = [n for n in names if n.startswith(DASHBOARD_PREFIX)]
    queries = [n for n in names if n.startswith(QUERY_PREFIX)]
    return dashboards, queries


def scan(root, out=None, verbose=True):
    """Scan every ``*.jar`` below *root* and write a JSON report.

    Returns the report dict (also written to *out*, default
    ``<repo>/kb/factory/_scan.json``).
    """
    root_path = Path(root).resolve()
    jars = sorted(root_path.rglob("*.jar"))
    pages, failures, jar_records = [], [], []
    failure_reasons = collections.Counter()

    for jar_path in jars:
        jar_rel = str(jar_path.relative_to(root_path)) if jar_path.is_relative_to(root_path) else str(jar_path)
        try:
            zf = zipfile.ZipFile(jar_path)
        except Exception as exc:  # noqa: BLE001 - report, never abort the scan
            failures.append({"jar": jar_rel, "entry": None, "reason": "zip: %s" % exc})
            failure_reasons["zip: %s" % type(exc).__name__] += 1
            continue
        with zf:
            names = zf.namelist()
            dashboards, queries = _jar_entries(names)
            jar_records.append(
                {
                    "jar": jar_rel,
                    "entries": len(names),
                    "pages": len(dashboards),
                    "query_entries": len(queries),
                    "query_entry_names": queries[:50],
                    "query_entry_types": sorted({t for t in map(_query_type, queries) if t is not None}),
                }
            )
            if not dashboards:
                failures.append({"jar": jar_rel, "entry": None, "reason": "no Dashboard-* entry"})
                failure_reasons["no Dashboard entry"] += 1
                continue
            meta = _meta_info(zf)
            for entry in dashboards:
                try:
                    node = G.parse(zf.read(entry))
                    pages.append(_page_record(node, jar_rel, entry, meta))
                except Exception as exc:  # noqa: BLE001
                    msg = "%s: %s" % (type(exc).__name__, exc)
                    failures.append({"jar": jar_rel, "entry": entry, "reason": msg})
                    failure_reasons[re.sub(r"\d+", "N", msg)] += 1

    report = {
        "root": str(root_path),
        "jars": len(jars),
        "pages": len(pages),
        "parsed": len(pages),
        "failed": len(failures),
        "failure_reasons": dict(failure_reasons.most_common()),
        "failures": failures,
        "jar_records": jar_records,
        "page_records": pages,
    }

    out_path = Path(out) if out else DEFAULT_OUT
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    if verbose:
        print("jars:      %d" % report["jars"])
        print("pages:     %d" % report["pages"])
        print("parsed:    %d" % report["parsed"])
        print("failed:    %d" % report["failed"])
        if failure_reasons:
            print("failure reasons:")
            for reason, cnt in failure_reasons.most_common():
                print("  %4d  %s" % (cnt, reason))
            print("first failures:")
            for f in failures[:10]:
                print("  %s :: %s" % (f["jar"], f["reason"]))
        print("scan json: %s" % out_path)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", help="directory that contains the exported *.jar files")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output JSON path")
    args = ap.parse_args(argv)
    scan(args.root, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
