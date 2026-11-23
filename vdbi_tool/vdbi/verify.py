"""Structural verification of a generated jar (no server needed)."""
from __future__ import annotations

import struct
import zipfile
import zlib

from . import g5io as G


def verify_jar(path: str) -> dict:
    try:
        with zipfile.ZipFile(path) as archive:
            return _verify(archive)
    except (OSError, zipfile.BadZipFile, ValueError, KeyError, IndexError, EOFError,
            struct.error, zlib.error) as exc:
        return {"ok": False, "problems": [f"cannot read jar: {exc}"]}


def _verify(zf):
    names = zf.namelist()
    report = {"entries": names, "ok": True, "problems": []}

    extra_assets = [n for n in names if n.split("/")[0].split("-")[0] not in ("metaInfo", "template_path", "Dashboard")]
    if len(names) < 3:
        report["problems"].append("expected at least 3 entries, found %d" % len(names))
    report["bundled_assets"] = extra_assets
    if "metaInfo" not in names:
        report["problems"].append("metaInfo missing")
        report["ok"] = False
        return report

    meta_bytes = zf.read("metaInfo")
    meta = G.parse(meta_bytes)
    report["meta_roundtrip"] = G.serialize(meta) == meta_bytes
    info_map = G.get(meta, "infoMap")
    info = _map_get(info_map, "info")
    if info is None:
        report["problems"].append("metaInfo.infoMap.info missing")
    else:
        report["page_name"] = G.val(G.get(info, "name"))
        report["page_id"] = G.val(G.get(info, "id"))
        size = G.get(info, "size")
        report["size"] = G.val(size)

    page_entry = [n for n in names if n.startswith("Dashboard-")]
    if not page_entry:
        report["problems"].append("page entry missing")
        report["ok"] = False
        return report

    body = zf.read(page_entry[0])
    page = G.parse(body)
    report["page_class"] = G.cls_of(page)
    report["page_roundtrip"] = G.serialize(page) == body

    for key in ("meta_roundtrip", "page_roundtrip"):
        if not report[key]:
            report["problems"].append(f"{key} differs from input")

    elems = G.map_dict(G.get(page, "elems")) or {}
    report["elements"] = {name: G.cls_of(node) for name, node in elems.items()}

    for name, element in elems.items():
        if element[1] == 202:  # TableElem
            model = G.get(element, "model")
            for qi in (G.get(model, "qinfos") or ("arr", []))[1]:
                cols = G.get(qi, "cols")
                if not cols or not cols[1]:
                    report["problems"].append(f"{name}: table has no bound columns")

    refs = []

    def walk(node, path=""):
        if not node:
            return
        if node[0] == "assetref":
            refs.append((path, node[1]["type"], node[1]["path"]))
        elif node[0] == "info":
            for key, value in node[2]:
                walk(value, path + "/" + key)
        elif node[0] == "arr":
            for item in node[1]:
                walk(item, path)
        elif node[0] in ("map16", "map22"):
            pairs = G.map_dict(node)
            if pairs:
                for key, value in pairs.items():
                    walk(value, path + "/" + str(key))

    walk(page)
    report["refs"] = refs

    qr = G.get(page, "qryRoot")
    leaves = []

    def collect(node, path=""):
        if node is None:
            return
        children = G.map_dict(G.get(node, "children"))
        if children:
            for key, value in children.items():
                collect(value, path + "/" + str(key))
        else:
            leaves.append((path, G.cls_of(node)))

    collect(qr)
    report["qry_leaves"] = leaves

    needed = {ref[2] for ref in refs if ref[1] == 16902}
    present = {leaf[0].replace("/Dashboard/", "", 1)[:-5] if leaf[0].endswith(".eqry")
               else leaf[0].replace("/Dashboard/", "", 1)
               for leaf in leaves if leaf[0].startswith("/Dashboard/")}
    for ref_path in needed:
        short = ref_path.replace("Dashboard/", "", 1)
        if short not in present:
            report["problems"].append("embedded query %s not found in qryRoot" % short)

    for leaf_path, cls in leaves:
        if leaf_path.startswith("/Dashboard/"):
            node = _find(qr, leaf_path)
            data = G.get(node, "data") if node else None
            if data and data[0] == "arr" and len(data[1]) == 0:
                report["problems"].append("empty query snapshot: " + leaf_path)

    bundled = {name[len("Query-16897-"):] for name in extra_assets if name.startswith("Query-16897-")}
    for query_path in bundled:
        name = "Query-16897-" + query_path
        try:
            query = G.parse(zf.read(name), hints=130)
            if G.get(query, "sql") is None or G.get(query, "ref") is None:
                report["problems"].append(f"{name}: missing SQL or connection")
        except (ValueError, IndexError, EOFError, struct.error) as exc:
            report["problems"].append(f"{name}: {exc}")
    for ref in {ref[2] for ref in refs if ref[1] == 16897}:
        if ref not in bundled:
            report["problems"].append("live query %s is neither bundled nor assumed deployed" % ref)
        else:
            report.setdefault("live_queries", []).append(ref)

    report["ok"] = report["ok"] and not report["problems"]
    return report


def _map_get(node, key, default=None):
    """Look up a key inside a standard map node (parallel key/value arrays)."""
    items = G.map_dict(node)
    return default if items is None else items.get(key, default)


def _find(folder, path):
    parts = [p for p in path.split("/") if p]
    node = folder
    for part in parts:
        children = G.map_dict(G.get(node, "children"))
        if not children or part not in children:
            return None
        node = children[part]
    return node
