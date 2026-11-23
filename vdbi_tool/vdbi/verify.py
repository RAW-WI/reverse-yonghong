"""Structural verification of a generated jar (no server needed)."""
from __future__ import annotations

import struct
import zipfile
import zlib

from . import g5io as G


def verify_jar(path: str) -> dict:
    """Verify a generated / cloned jar without a server.

    The wire profile is auto-detected (11.0 / 10.2) and restored afterwards, so
    this works for both 10.2 build output and 11.0 cloned resource-export pages.
    """
    prev = "11.0" if G.ASSETREF_IDX == 681 else "10.2"
    try:
        with zipfile.ZipFile(path) as archive:
            return _verify_jar(archive)
    except (OSError, zipfile.BadZipFile, ValueError, KeyError, IndexError, EOFError,
            struct.error, zlib.error) as exc:
        return {"ok": False, "problems": [f"cannot read jar: {exc}"]}
    finally:
        G.set_version_profile(prev)


def _verify_jar(zf):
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
    page_entries = [n for n in names if n.startswith("Dashboard-")]

    # auto-detect the wire profile from the page's ``ver`` entry, then fall
    # back to trial parsing (metaInfo has no ``ver`` entry to sniff)
    profile = G.detect_version(zf.read(page_entries[0])) if page_entries else None
    if profile is not None:
        G.set_version_profile(profile)
    else:
        for candidate in ("11.0", "10.2"):
            G.set_version_profile(candidate)
            try:
                G.parse(meta_bytes)
                if page_entries:
                    G.parse(zf.read(page_entries[0]))
                profile = candidate
                break
            except Exception:  # noqa: BLE001 - try the other profile
                continue
    if profile is None:
        report["problems"].append("metaInfo/page cannot be parsed with 11.0 or 10.2")
        report["ok"] = False
        return report
    report["wire_profile"] = profile

    def collect_refs(node, out, path=""):
        if not node:
            return out
        if node[0] == "assetref":
            out.append((path, node[1]["type"], node[1]["path"]))
        elif node[0] == "info":
            for key, value in node[2]:
                collect_refs(value, out, path + "/" + key)
        elif node[0] == "arr":
            for item in node[1]:
                collect_refs(item, out, path)
        elif node[0] in ("map16", "map22"):
            pairs = G.map_dict(node)
            if pairs:
                for key, value in pairs.items():
                    collect_refs(value, out, path + "/" + str(key))
        return out

    meta = G.parse(meta_bytes)
    report["meta_roundtrip"] = G.serialize(meta) == meta_bytes
    info_map = G.get(meta, "infoMap")
    info = _map_get(info_map, "info")

    # pick the dashboard marked selected=true in metaInfo (resource bundles can
    # carry several pages: the selected one + linked/dependency pages)
    selected_path = selected_id = None
    infos = G.get(meta, "infos")
    if infos and infos[0] == "arr":
        for asset_info in infos[1]:
            ref = G.get(asset_info, "ref")
            d = ref[1] if ref and ref[0] == "assetref" else {}
            if d.get("type") in (16640, 16643) and G.val(G.get(asset_info, "selected")):
                selected_path, selected_id = d.get("path"), d.get("assetId")
                break

    page_entry = None
    if selected_path:
        for n in page_entries:
            if n.endswith(selected_path):
                page_entry = n
                break
        if page_entry is None and selected_id:
            for n in page_entries:
                pnode = G.parse(zf.read(n), hints=2)
                props = G.get(pnode, "props")
                if props and props[0] == "info" and G.val(G.get(props, "id")) == selected_id:
                    page_entry = n
                    break
    if page_entry is None and page_entries:
        page_entry = page_entries[0]

    if info is None:
        # Product template jars leave infoMap null; resource-deployment bundles
        # use infoMap for other data (geomap/...).  In both cases the dashboard
        # entry path carries the page name, so don't flag a missing info block.
        if page_entry:
            parts = page_entry.split("/")
            if len(parts) >= 2:
                report["page_name"] = parts[-1]
                if "__template__" in parts:
                    report["page_id"] = parts[-2]
        else:
            report["problems"].append("metaInfo.infoMap.info missing")
    else:
        report["page_name"] = G.val(G.get(info, "name"))
        report["page_id"] = G.val(G.get(info, "id"))
        size = G.get(info, "size")
        report["size"] = G.val(size)

    if not page_entry:
        report["problems"].append("page entry missing")
        report["ok"] = False
        return report

    if selected_id:
        report["page_id"] = selected_id

    # parse every dashboard (resource bundles can contain linked pages)
    pages = {}
    all_refs = []
    for n in page_entries:
        raw = zf.read(n)
        node = G.parse(raw, hints=2)
        pages[n] = node
        all_refs.extend(collect_refs(node, []))
        report.setdefault("pages", []).append({
            "entry": n, "class": G.cls_of(node),
            "roundtrip": G.serialize(node, hints=2) == raw,
        })

    body = zf.read(page_entry)
    page = pages[page_entry]
    if "page_id" not in report:
        props = G.get(page, "props")
        pid = G.val(G.get(props, "id")) if props and props[0] == "info" else None
        if pid:
            report["page_id"] = pid
    report["page_class"] = G.cls_of(page)
    report["page_roundtrip"] = G.serialize(page, hints=2) == body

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

    report["refs"] = collect_refs(page, [])
    refs = report["refs"]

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

    live_types = (16897, 16904, 16910, 16916)
    bundled = {name.split("-", 2)[2] for name in extra_assets if name.startswith("Query-")}
    for name in extra_assets:
        if not name.startswith("Query-16897-"):
            continue
        try:
            query = G.parse(zf.read(name), hints=130)
            if G.get(query, "ref") is None:
                report["problems"].append(f"{name}: missing connection")
            # 11.0 direct-table queries drop ``sql`` and bind via ``selectedInfo``
            if G.get(query, "sql") is None and G.get(query, "selectedInfo") is None:
                report["problems"].append(f"{name}: missing SQL")
        except (ValueError, IndexError, EOFError, struct.error) as exc:
            report["problems"].append(f"{name}: {exc}")
    for ref in {ref[2] for ref in all_refs if ref[1] in live_types}:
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
