"""Clone a resource-export page into a live-query template jar.

The factory has two different export paths:

* **导出为模板** — one self-contained page jar.  Queries are embedded as
  ``.eqry`` result snapshots (``AssetRef type=16902``); no SQL, no connection.
* **资源部署 → 资源导出** — a deployment bundle.  Pages keep live query refs
  (``type=16897`` / ``16904`` / ``16910`` / ``16916``), and the bundle also
  carries the query assets (SQL / direct table), the theme and the table styles.

This module takes a resource-export jar, picks the selected dashboard and writes
a **template jar that keeps the live query refs**, so importing it creates a
page that executes the original SQL against the same connection (e.g. 新动力)
instead of showing stale snapshots.

Wire shape of the output (same as ``build`` live mode)::

    metaInfo
    template_path/<pageId>.png
    Dashboard-<16640|16643>-__template__/<pageId>/<pageName>
    Query-16897-<queryPath>
    Query-16904-<queryPath>      # composite
    Query-16910-<queryPath>      # flow
    Query-16916-<queryPath>      # REST
    Theme-17408-__template__/<pageId>/<themeName>
    TableStyle-17920-<stylePath>

Connections are **not** copied by default: the target server must already have
the same connection paths/ids (the factory already has 新动力 / 永洪填报).
Use ``with_connections=True`` to copy them as well (this may overwrite the
target's connection assets).

Only vividime 11.x resource exports are supported (the factory is 11.0.6b).
"""
from __future__ import annotations

import copy
import os
import time
import zipfile

from . import g5io as G
from . import png

# class indices (same in 11.x)
I_META_INFO = 1151
I_ASSET_INFO = 1150

# query asset types that live in a resource-export jar
QTYPES = (16897, 16904, 16910, 16916)
PAGE_TYPES = (16640, 16643)


def _parse(raw: bytes):
    return G.parse(raw, hints=2)


def _ser(node) -> bytes:
    return G.serialize(node, hints=2)


def _walk_refs(node, path="", out=None):
    """Collect ``(path, type, target, assetId)`` for every AssetRef."""
    if out is None:
        out = []
    t = node[0]
    if t == "assetref":
        d = node[1]
        out.append((path, d.get("type"), d.get("path", ""), d.get("assetId"), d))
    elif t == "info":
        for k, v in node[2]:
            _walk_refs(v, path + "." + k, out)
    elif t == "arr":
        for i, v in enumerate(node[1]):
            _walk_refs(v, path + "[%d]" % i, out)
    elif t in ("map16", "map22"):
        mm = G.map_dict(node)
        if mm is not None:
            for k, v in mm.items():
                _walk_refs(v, path + "." + str(k), out)
        else:
            for k, v in node[1]:
                _walk_refs(v, path + "." + k, out)
    return out


def _entry_for(names, prefix: str, path: str):
    """Find ``<prefix><path>`` in the zip, allowing an extra dir before path."""
    direct = prefix + path
    if direct in names:
        return direct
    for n in names:
        if n.startswith(prefix) and (n.endswith("/" + path) or n.endswith(path)):
            return n
    base = path.split("/")[-1]
    hits = [n for n in names if n.startswith(prefix) and n.split("/")[-1] == base]
    return hits[0] if len(hits) == 1 else None


def _rewrite_page_refs(dash, selected_id, selected_path, new_path, new_id, source_name):
    """Point parameter owners / this-page refs at the cloned page.

    ``source_name`` is the **old** page name (the basename used by the export);
    do not use the new name here, otherwise renamed clones leave parameter
    owners pointing at the source page copy.
    """
    changed = []

    def walk(n, path=""):
        t = n[0]
        if t == "assetref":
            d = n[1]
            if d.get("type") in PAGE_TYPES:
                target = d.get("path", "")
                hit = d.get("assetId") == selected_id or target == selected_path
                # parameters declare their owner page; the export may point at
                # another copy of the same page (same old basename)
                if path.startswith(".params") or path.startswith("$.params"):
                    if target.split("/")[-1] == source_name:
                        hit = True
                if hit:
                    d["path"] = new_path
                    d["assetId"] = new_id
                    changed.append((path, target, new_path))
        elif t == "info":
            for k, v in n[2]:
                walk(v, path + "." + k)
        elif t == "arr":
            for i, v in enumerate(n[1]):
                walk(v, path + "[%d]" % i)
        elif t in ("map16", "map22"):
            for k, v in n[1]:
                walk(v, path + "." + k)

    walk(dash, "$")
    return changed


def _rewrite_page_id_refs(node, old_path, old_id, new_path, new_id):
    """Replace page refs matching *old_path*/*old_id* anywhere in *node*."""
    changed = 0

    def walk(n):
        nonlocal changed
        t = n[0]
        if t == "assetref":
            d = n[1]
            if d.get("type") in PAGE_TYPES and (
                    d.get("path") == old_path or d.get("assetId") == old_id):
                d["path"] = new_path
                d["assetId"] = new_id
                changed += 1
        elif t == "info":
            for _k, v in n[2]:
                walk(v)
        elif t == "arr":
            for v in n[1]:
                walk(v)
        elif t in ("map16", "map22"):
            for _k, v in n[1]:
                walk(v)

    walk(node)
    return changed


def _rewrite_theme_refs(dash, theme_id, theme_path, new_theme_path):
    changed = []

    def walk(n, path=""):
        t = n[0]
        if t == "assetref":
            d = n[1]
            if d.get("type") == 17408 and (d.get("assetId") == theme_id or d.get("path") == theme_path):
                d["path"] = new_theme_path
                changed.append((path, theme_path, new_theme_path))
        elif t == "info":
            for k, v in n[2]:
                walk(v, path + "." + k)
        elif t == "arr":
            for i, v in enumerate(n[1]):
                walk(v, path + "[%d]" % i)
        elif t in ("map16", "map22"):
            for k, v in n[1]:
                walk(v, path + "." + k)

    walk(dash, "$")
    return changed


def _asset_info(type_, path, asset_id, selected, deps, ver, release_ver):
    entries = [("ver", G.S(ver))]
    if release_ver:
        entries.append(("releaseVer", G.S(release_ver)))
    entries += [
        ("ref", G.ASSETREF(type_, path, asset_id)),
        ("selected", G.B(selected)),
        ("deps", G.ARR([G.ASSETREF(t, p, i) for t, p, i in deps])),
    ]
    return G.INFO(I_ASSET_INFO, entries)


def _write_entries(out, out_entries):
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for entry_name, data in out_entries:
            info = zipfile.ZipInfo(entry_name, date_time=time.localtime()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.flag_bits |= 0x800
            info.external_attr = 0o600 << 16
            zf.writestr(info, data)


def _self_check(out):
    with zipfile.ZipFile(out) as zf:
        for entry_name in zf.namelist():
            if not entry_name.endswith(".png"):
                _parse(zf.read(entry_name))


def _copy_meta_node(meta, key, default):
    node = G.get(meta, key)
    return copy.deepcopy(node) if node is not None else default


def _clone_complete_bundle(src, out, entries, names, meta, assets, selected,
                           page_entry, page_name, pid, page_path, ver, release_ver,
                           with_connections, warnings):
    """Resource format for a single-page export: keep the whole source closure.

    A single-page resource export is already the page + its dependencies
    (linked fill pages, both connections, theme/styles).  Copy all of it,
    rename only the selected dashboard, and update the page refs in the
    metaInfo and in every copied asset.
    """
    old_path = selected["path"]
    old_id = selected["assetId"]
    page_type = selected["type"]
    source_name = old_path.split("/")[-1]

    infos = []
    for info in G.get(meta, "infos")[1]:
        ref = G.get(info, "ref")
        d = ref[1] if ref and ref[0] == "assetref" else {}
        typ, path, aid = d.get("type"), d.get("path"), d.get("assetId")
        if typ == 16903 and not with_connections:
            continue
        is_selected = typ in PAGE_TYPES and (path == old_path or aid == old_id)
        if is_selected:
            typ, path, aid = page_type, page_path, pid
        deps = []
        dep_node = G.get(info, "deps")
        if dep_node and dep_node[0] == "arr":
            for dep in dep_node[1]:
                dd = dep[1]
                dt, dp, di = dd.get("type"), dd.get("path"), dd.get("assetId")
                if dt in PAGE_TYPES and (dp == old_path or di == old_id):
                    dt, dp, di = page_type, page_path, pid
                deps.append((dt, dp, di))
        infos.append(_asset_info(typ, path, aid, bool(is_selected), deps, ver, release_ver))

    meta_out = _ser(G.INFO(I_META_INFO, [
        ("jname", G.S(page_name)),
        ("over", G.B(False)),
        ("desc", _copy_meta_node(meta, "desc", G.S(""))),
        ("ptype", G.S("z")),
        ("infos", G.ARR(infos)),
        ("infoMap", _copy_meta_node(meta, "infoMap", G.MAP_STD([]))),
        ("warningMsgs", _copy_meta_node(meta, "warningMsgs", G.ARR([]))),
        ("renameMap", _copy_meta_node(meta, "renameMap", G.MAP_STD([]))),
    ]))

    out_entries = [("metaInfo", meta_out)]
    rewritten = 0
    for name in names:
        if name == "metaInfo":
            continue
        raw = entries[name]
        if name.startswith("template_path/"):
            out_entries.append((name, raw))
            continue
        if name.startswith("Query-16903-") and not with_connections:
            continue
        node = _parse(raw)
        if name == page_entry:
            props = G.get(node, "props")
            if props is not None and props[0] == "info":
                G.set_(props, "id", G.S(pid))
            _rewrite_page_refs(node, old_id, old_path, page_path, pid, source_name)
            out_entries.append(("Dashboard-%d-%s" % (page_type, page_path), _ser(node)))
        else:
            rewritten += _rewrite_page_id_refs(node, old_path, old_id, page_path, pid)
            out_entries.append((name, _ser(node)))

    # collect summaries from the source metaInfo
    q_summary, conn_summary, style_summary = [], [], []
    theme_path = None
    for a in assets:
        if a["type"] in QTYPES:
            q_summary.append({"type": a["type"], "path": a["path"]})
        elif a["type"] == 16903 and with_connections:
            conn_summary.append(a["path"])
        elif a["type"] == 17920:
            style_summary.append(a["path"])
        elif a["type"] == 17408:
            theme_path = a["path"]

    _write_entries(out, out_entries)
    _self_check(out)

    return {
        "src": src,
        "out": out,
        "format": "resource",
        "page": page_name,
        "page_id": pid,
        "page_path": page_path,
        "page_type": page_type,
        "queries": q_summary,
        "theme": theme_path,
        "styles": style_summary,
        "connections": conn_summary,
        "rewritten_page_refs": rewritten,
        "warnings": warnings,
        "self_check": "ok",
        "entries": [e for e, _ in out_entries],
        "bundled_assets": len(out_entries) - 1,
    }


def clone_resource_jar(src: str, out: str, page: str = None, name: str = None,
                       preview: str = None, with_connections: bool = None,
                       output_format: str = "resource", folder: str = None) -> dict:
    """Clone the selected page of a resource-export jar.

    ``output_format``:

    * ``"resource"`` (default) — a **资源部署** bundle: dashboard + query assets
      + connections + theme/styles, all native 11.0, under ``R2-按项目/...``.
    * ``"template"`` — a **报告模板** jar with live queries, under
      ``Dashboard-16640-__template__/<pageId>/<pageName>``.

    The wire profile is switched to 11.0 for the duration of the call and then
    restored, so the function is safe to use from tests and long-lived callers.
    """
    output_format = (output_format or "resource").lower()
    if output_format not in ("resource", "template"):
        raise ValueError("output_format must be 'resource' or 'template'")
    if with_connections is None:
        # a complete deployment bundle carries its connections; a template jar
        # normally relies on the target server's existing connections
        with_connections = output_format == "resource"
    prev = "11.0" if G.ASSETREF_IDX == 681 else "10.2"
    G.set_version_profile("11.0")
    try:
        return _clone_resource_jar(
            src, out, page=page, name=name, preview=preview,
            with_connections=with_connections, output_format=output_format,
            folder=folder)
    finally:
        G.set_version_profile(prev)


def _clone_resource_jar(src: str, out: str, page: str = None, name: str = None,
                        preview: str = None, with_connections: bool = False,
                        output_format: str = "resource", folder: str = None) -> dict:
    """Implementation; the caller owns the wire profile.

    Parameters
    ----------
    src : str
        Resource-export jar (``metaInfo`` + ``Dashboard-*`` + ``Query-*`` ...).
    out : str
        Output template jar.
    page : str, optional
        Page name or path fragment; defaults to the dashboard with
        ``selected=true``.
    name : str, optional
        New page name; defaults to ``<source page name>-live`` so importing is
        unlikely to overwrite the source page.
    preview : str, optional
        PNG for ``template_path/<pageId>.png``; defaults to a flat placeholder.
    with_connections : bool
        Also copy ``Query-16903-*`` connection assets.  Defaults to ``True``
        for ``output_format="resource"`` (a complete deployment bundle) and
        ``False`` for ``"template"``.
    output_format : str
        ``"resource"`` (default) or ``"template"``.
    folder : str, optional
        Resource format only: target folder under
        ``R2-按项目/R2_P010 HE三期可视化开发项目/``.  Defaults to the source
        page's parent folder.
    """
    with zipfile.ZipFile(src) as zf:
        names = zf.namelist()
        entries = {n: zf.read(n) for n in names}

    if "metaInfo" not in entries:
        raise ValueError("not a vividime resource-export jar: metaInfo missing")

    meta = _parse(entries["metaInfo"])
    assets = []
    ver = "11.0"
    release_ver = "11.0.6b"
    for info in G.get(meta, "infos")[1]:
        r = G.get(info, "ref")
        d = r[1] if r and r[0] == "assetref" else {}
        iv = G.val(G.get(info, "ver"))
        if iv:
            ver = iv
        rv = G.val(G.get(info, "releaseVer"))
        if rv:
            release_ver = rv
        assets.append({
            "type": d.get("type"),
            "path": d.get("path", ""),
            "assetId": d.get("assetId"),
            "selected": bool(G.val(G.get(info, "selected"))),
            "deps": G.get(info, "deps"),
        })

    selected_pages = [a for a in assets if a["type"] in PAGE_TYPES and a["selected"]]
    all_selected_pages = list(selected_pages)
    if page:
        exact = [a for a in selected_pages
                 if a["path"] == page or a["path"].endswith("/" + page)]
        selected_pages = exact or [a for a in selected_pages if page in a["path"]]
    if not selected_pages:
        raise ValueError("no selected dashboard found; pass page='<name>'")
    if len(selected_pages) > 1:
        raise ValueError("multiple selected dashboards match; pass the full page path")
    selected = selected_pages[0]

    page_type = selected["type"]
    page_entry = _entry_for(names, "Dashboard-%d-" % page_type, selected["path"])
    if not page_entry:
        raise ValueError("dashboard entry not found for %s" % selected["path"])

    dash = _parse(entries[page_entry])
    source_name = selected["path"].split("/")[-1]
    # default to a distinct name so importing cannot overwrite the source page
    page_name = name or (source_name + "-live")
    pid = "本地_%s_%d_32" % (page_name, int(time.time() * 1000))
    if output_format == "resource":
        # 资源部署: keep the report tree path, only rename the page
        parts = selected["path"].split("/")
        source_parent = "/".join(parts[:-1])
        if folder:
            root = "/".join(parts[:2]) if len(parts) >= 3 else source_parent
            target_parent = root + "/" + folder.strip("/")
        else:
            target_parent = source_parent
        page_path = (target_parent + "/" if target_parent else "") + page_name
    else:
        page_path = "__template__/%s/%s" % (pid, page_name)

    warnings = []
    if output_format == "resource":
        if preview:
            warnings.append("resource deployment bundles carry no template_path thumbnail")
        if len(all_selected_pages) == 1:
            # A single-page export is already a complete closure (page + linked
            # fill page + both connections + theme/styles): keep all of it.
            return _clone_complete_bundle(
                src, out, entries, names, meta, assets, selected, page_entry,
                page_name, pid, page_path, ver, release_ver,
                with_connections, warnings)

    # ---- queries (transitive through flow / composite nodes) ----
    queue = []
    qtypes = {}
    for _p, typ, target, _aid, _d in _walk_refs(dash):
        if typ in QTYPES and target and target not in qtypes:
            qtypes[target] = typ
            queue.append(target)

    queries = []
    while queue:
        target = queue.pop(0)
        entry = _entry_for(names, "Query-%d-" % qtypes[target], target)
        if not entry:
            warnings.append("query entry missing: %s" % target)
            continue
        node = _parse(entries[entry])
        queries.append({"path": target, "type": qtypes[target], "entry": entry, "node": node})
        for _p, typ, t2, _aid, _d in _walk_refs(node):
            if typ in QTYPES and t2 and t2 not in qtypes:
                qtypes[t2] = typ
                queue.append(t2)

    # basic queries before flow/composite/REST: makes dependency order explicit
    queries.sort(key=lambda q: (0 if q["type"] == 16897 else 1, q["type"], q["path"]))

    # ---- page identity / parameter owners ----
    props = G.get(dash, "props")
    if props is not None and props[0] == "info":
        G.set_(props, "id", G.S(pid))
    page_refs = _rewrite_page_refs(dash, selected["assetId"], selected["path"],
                                   page_path, pid, source_name)

    # ---- theme ----
    theme_id = G.val(G.get(dash, "themeId"))
    theme_asset = None
    for a in assets:
        if a["type"] == 17408 and (a["assetId"] == theme_id or a["path"].split("/")[-1] == theme_id):
            theme_asset = a
            break
    if theme_asset is None:
        for a in assets:
            if a["type"] == 17408:
                theme_asset = a
                break
    theme_entry = None
    theme_path = None
    if theme_asset:
        theme_entry = _entry_for(names, "Theme-17408-", theme_asset["path"])
        if theme_entry:
            theme_name = theme_asset["path"].split("/")[-1]
            if output_format == "template":
                theme_path = "__template__/%s/%s" % (pid, theme_name)
                _rewrite_theme_refs(dash, theme_asset["assetId"], theme_asset["path"], theme_path)
            else:
                # 资源部署 keeps the shared theme path; dashboard refs already match
                theme_path = theme_asset["path"]
        else:
            warnings.append("theme entry missing: %s" % theme_asset["path"])

    # ---- table styles ----
    styles = []
    for a in assets:
        if a["type"] != 17920:
            continue
        entry = _entry_for(names, "TableStyle-17920-", a["path"])
        if entry:
            styles.append({"asset": a, "entry": entry})
        else:
            warnings.append("table style entry missing: %s" % a["path"])

    # ---- connections (optional, only those actually referenced by queries) ----
    conn_paths = set()
    for q in queries:
        for _p, typ, target, _aid, _d in _walk_refs(q["node"]):
            if typ == 16903 and target:
                conn_paths.add(target)
    conn_assets = [a for a in assets if a["type"] == 16903 and a["path"] in conn_paths]
    conn_entries = []
    if with_connections:
        for a in conn_assets:
            entry = _entry_for(names, "Query-16903-", a["path"])
            if entry:
                conn_entries.append((entry, a))
            else:
                warnings.append("connection entry missing: %s" % a["path"])

    # ---- metaInfo ----
    qids = {}
    for q in queries:
        qids[q["path"]] = G.val(G.get(G.get(q["node"], "props"), "id"))

    if output_format == "template":
        infos = [_asset_info(page_type, page_path, None, True, [], ver, release_ver)]
        for q in queries:
            deps = []
            seen = set()
            for _p, typ, target, aid, _d in _walk_refs(q["node"]):
                if typ not in (16903,) + QTYPES or not target or target == q["path"]:
                    continue
                key = (typ, target, aid)
                if key in seen:
                    continue
                seen.add(key)
                deps.append((typ, target, aid))
            infos.append(_asset_info(q["type"], q["path"], qids[q["path"]], True, deps, ver, release_ver))
        if theme_asset and theme_entry:
            infos.append(_asset_info(17408, theme_path, theme_asset["assetId"], False, [], ver, release_ver))
        for s in styles:
            infos.append(_asset_info(17920, s["asset"]["path"], s["asset"]["assetId"], False, [], ver, release_ver))
        if conn_entries:
            for _entry, a in conn_entries:
                infos.append(_asset_info(16903, a["path"], a["assetId"], False, [], ver, release_ver))

        meta_out = _ser(G.INFO(I_META_INFO, [
            ("jname", G.S(page_name)),
            ("over", G.B(True)),
            ("ptype", G.S("z")),
            ("infos", G.ARR(infos)),
            ("infoMap", ("null",)),
            ("warningMsgs", ("null",)),
            ("renameMap", ("null",)),
        ]))
    else:
        # 资源部署 metaInfo: ptype=z/over=false, theme/styles/connections as
        # selected=false dependencies.  The dependency edges mirror the factory
        # export (query -> dashboard, connection -> queries, theme/styles ->
        # dashboard) but the exact edges are informational for the import.
        dash_ref = (page_type, page_path, pid)
        theme_ref = (17408, theme_path, theme_asset["assetId"]) if (theme_asset and theme_entry) else None
        query_refs = [(q["type"], q["path"], qids[q["path"]]) for q in queries]
        infos = [_asset_info(page_type, page_path, pid, True, [], ver, release_ver)]
        for q in queries:
            infos.append(_asset_info(q["type"], q["path"], qids[q["path"]], False,
                                     [dash_ref], ver, release_ver))
        if theme_ref:
            infos.append(_asset_info(17408, theme_path, theme_asset["assetId"], False,
                                     [dash_ref], ver, release_ver))
        for s in styles:
            deps = [dash_ref] + ([theme_ref] if theme_ref else [])
            infos.append(_asset_info(17920, s["asset"]["path"], s["asset"]["assetId"], False,
                                     deps, ver, release_ver))
        for _entry, a in conn_entries:
            infos.append(_asset_info(16903, a["path"], a["assetId"], False,
                                     query_refs, ver, release_ver))

        info_map = G.get(meta, "infoMap")
        warn_msgs = G.get(meta, "warningMsgs")
        rename_map = G.get(meta, "renameMap")
        meta_out = _ser(G.INFO(I_META_INFO, [
            ("jname", G.S(page_name)),
            ("over", G.B(False)),
            ("desc", G.S("")),
            ("ptype", G.S("z")),
            ("infos", G.ARR(infos)),
            ("infoMap", copy.deepcopy(info_map) if info_map is not None else G.MAP_STD([])),
            ("warningMsgs", copy.deepcopy(warn_msgs) if warn_msgs is not None else G.ARR([])),
            ("renameMap", copy.deepcopy(rename_map) if rename_map is not None else G.MAP_STD([])),
        ]))

    # ---- output ----
    out_entries = [("metaInfo", meta_out)]
    if output_format == "template":
        if preview and os.path.exists(preview):
            with open(preview, "rb") as fh:
                out_entries.append(("template_path/%s.png" % pid, fh.read()))
        else:
            if preview:
                warnings.append("preview not found, using placeholder: %s" % preview)
            out_entries.append(("template_path/%s.png" % pid, png.solid(480, 300)))
    out_entries.append(("Dashboard-%d-%s" % (page_type, page_path), _ser(dash)))
    for q in queries:
        out_entries.append(("Query-%d-%s" % (q["type"], q["path"]), _ser(q["node"])))
    if theme_entry:
        out_entries.append(("Theme-17408-%s" % theme_path, entries[theme_entry]))
    for s in styles:
        out_entries.append((s["entry"], entries[s["entry"]]))
    for entry, _a in conn_entries:
        out_entries.append((entry, entries[entry]))

    _write_entries(out, out_entries)
    _self_check(out)

    return {
        "src": src,
        "out": out,
        "format": output_format,
        "page": page_name,
        "page_id": pid,
        "page_path": page_path,
        "page_type": page_type,
        "queries": [{"type": q["type"], "path": q["path"]} for q in queries],
        "theme": theme_path,
        "styles": [s["asset"]["path"] for s in styles],
        "connections": [a["path"] for _e, a in conn_entries],
        "rewritten_page_refs": page_refs,
        "warnings": warnings,
        "self_check": "ok",
        "entries": [e for e, _ in out_entries],
    }
