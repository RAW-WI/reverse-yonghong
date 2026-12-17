"""Native vividime 11.0 resource-deployment builder.

The 10.2 builder (``build.py``) reads element prototypes from a local 10.2
``bihome``.  This module keeps the same page-assembly logic but feeds it an
**11.0 donor library** extracted from a factory resource export
(``vdbi/bihome11``), then packages the result as a **资源部署** bundle:

    metaInfo                         # ptype=z, over=false
    Dashboard-16640-R2-按项目/.../<page>
    Query-16897-D2-按项目/.../<query>  # live SQL / direct table
    Query-16903-___CONNECTION___/...  # 新动力 + 永洪填报
    Theme-17408-custom/新动力可视化项目
    TableStyle-17920-custom/...

The factory import path is 「资源部署」 (not 「报告模板」).  No 10.2 bihome is
required; the 11.0 donor library is generated from a resource-export jar by
``scripts/make_bihome11.py``.
"""
from __future__ import annotations

import copy
import os
import time
import uuid
import zipfile

from . import bindings, build
from . import filterbar
from . import g5io as G
from . import naming, theming

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BIHOME11 = os.path.join(HERE, "bihome11")
REPO = os.path.dirname(os.path.dirname(HERE))
DEFAULT_DONOR = os.path.join(
    REPO, "报告页面", "工厂已有页面导出", "资源导出", "工艺管理中心.jar")

I_META_INFO = 1151
I_ASSET_INFO = 1150
I_SELECTED_INFO = 149
I_PARAM_INFO = 52

RS = "R2-按项目/R2_P010 HE三期可视化开发项目"
DS = "D2-按项目/D2-P010 HE三期可视化开发项目"
THEME_ID = "custom_4D9370CF-650C-4D7E-95AB-7D08AD6E530B"
THEME_PATH = "custom/新动力可视化项目"

CONNECTIONS = {
    "新动力": ("___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力",
             "25eba283-7b64-4827-a8e6-204545977ac2"),
    "永洪填报": ("___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报",
              "87cd8359-7e25-4035-961d-862e7dd37bc9"),
}

DTYPE = {
    "string": (True, 2, 12),
    "bool": (True, 3, -7),
    "number": (False, 10, 3),
    "double": (False, 5, 3),
    "int": (False, 11, -5),
    "timestamp": (True, 12, 93),
    "date": (True, 13, 91),
}


def _parse(raw):
    return G.parse(raw, hints=2)


def _ser(node):
    return G.serialize(node, hints=2)


def _entry(names, suffix):
    suffix = suffix.replace("\\", "/")
    for n in names:
        if n == suffix or n.endswith("/" + suffix) or n.endswith(suffix):
            return n
    raise KeyError("donor entry not found: " + suffix)


def _asset_info(type_, path, asset_id, selected, deps, ver="11.0", release="11.0.6b"):
    return G.INFO(I_ASSET_INFO, [
        ("ver", G.S(ver)),
        ("releaseVer", G.S(release)),
        ("ref", G.ASSETREF(type_, path, asset_id)),
        ("selected", G.B(selected)),
        ("deps", G.ARR([G.ASSETREF(t, p, i) for t, p, i in deps])),
    ])


def _columns(data):
    cols = bindings.columns_for(data)
    if not cols:
        raise ValueError("11.0 live build needs data.columns (the SQL output columns)")
    out = []
    for c in cols:
        name = c["name"]
        typ = c.get("type") or c.get("logical") or "string"
        if typ not in DTYPE:
            raise ValueError(f"{name}: 未知列类型 {typ!r}")
        dim, dtype, db_type = DTYPE[typ]
        out.append({
            "name": name,
            "label": c.get("label") or name,
            "type": typ,
            "dim": bool(c.get("dim", dim)),
            "dtype": int(c.get("dtype", dtype)),
            "db_type": int(c.get("db_type", db_type)),
        })
    return out


def _connection(value):
    """Resolve '新动力' / '永洪填报' / a full connection path."""
    if not value:
        return "新动力", CONNECTIONS["新动力"]
    for name, pair in CONNECTIONS.items():
        if value == name or value == pair[0]:
            return name, pair
    raise ValueError(f"未知连接 {value!r}，请明确使用现有连接 新动力 或 永洪填报")


def _bcols(columns, proto):
    out = []
    for c in columns:
        node = copy.deepcopy(proto)
        G.set_(node, "name", G.S(c["name"]))
        G.set_(node, "dtype", G.BY(c["dtype"]))
        G.set_(node, "db_type", G.I(c["db_type"]))
        G.set_(node, "dim", G.B(c["dim"]))
        G.set_(node, "stype", G.BY(0))
        G.set_(node, "frags", G.BY(-1))
        G.set_(node, "showType", G.BY(0))
        G.set_(node, "isAdvance", G.B(False))
        G.set_(node, "dlvl", G.BY(0))
        G.set_(node, "view", G.S(c["label"]))
        out.append(node)
    return out


def _selected(catalog, table, direct):
    if direct:
        return G.INFO(I_SELECTED_INFO, [
            ("isDirect", G.B(True)),
            ("catalog", G.S(catalog)),
            ("table", G.S(table)),
            ("opens", G.ARR([
                G.ASSETREF(-30719, catalog, "_NO_SUPPORT_"),
                G.ASSETREF(-30716, catalog + "/表", "_NO_SUPPORT_"),
                G.ASSETREF(18435, catalog + "/表/" + table),
            ])),
            ("type", G.I(18435)),
        ])
    if catalog and table:
        return G.INFO(I_SELECTED_INFO, [
            ("isDirect", G.B(False)),
            ("catalog", G.S(catalog)),
            ("table", G.S(table)),
            ("opens", G.ARR([
                G.ASSETREF(-30719, catalog, "_NO_SUPPORT_"),
                G.ASSETREF(-30716, catalog + "/表", "_NO_SUPPORT_"),
                G.ASSETREF(18435, catalog + "/表/" + table),
            ])),
            ("type", G.I(18435)),
        ])
    return G.INFO(I_SELECTED_INFO, [
        ("isDirect", G.B(False)),
        ("opens", G.ARR([])),
        ("type", G.I(0)),
    ])


def _params(data, proto, query_path, qid):
    out = []
    for p in data.get("params") or []:
        name = p if isinstance(p, str) else p.get("name")
        dtype = 2 if isinstance(p, str) else int(p.get("dtype", 2))
        # ``multi`` is what makes ``IN ?{NAME}`` accept the comma-separated
        # value list a 下拉列表参数 (ListParamElem) publishes.  The 11.0
        # factory writes ``multi=True`` on the Query-16897 ParamInfo as well.
        multi = False if isinstance(p, str) else bool(p.get("multi", False))
        values = [] if isinstance(p, str) else list(p.get("values") or [])
        node = copy.deepcopy(proto)
        G.set_(node, "name", G.S(name))
        G.set_(node, "view", G.S(name))
        G.set_(node, "dtype", G.BY(dtype))
        G.set_(node, "owner", G.ASSETREF(16897, query_path, qid))
        G.set_(node, "multi", G.B(multi))
        G.set_(node, "nullBlank", G.B(False))
        G.set_(node, "strategy", G.B(False))
        G.set_(node, "isAdvance", G.B(False))
        G.set_(node, "values", G.ARR([G.S(str(v)) for v in values]))
        G.set_(node, "direct", G.BY(1))
        G.set_(node, "srctype", G.BY(0))
        G.set_(node, "popup", G.B(True))
        G.set_(node, "stype", G.BY(0))
        G.set_(node, "onlyOne", G.B(False))
        G.set_(node, "editable", G.B(True))
        G.set_(node, "hiddenInNest", G.B(False))
        G.set_(node, "defaultType", G.BY(0))
        out.append(node)
    return out


def make_query11(data, qpath, qid, conn_path, conn_id, sql_donor, direct_donor,
                 param_donor, default_schema="ads_maf_xdl"):
    data = dict(data)
    sql = data.get("sql")
    table = data.get("table")
    schema = data.get("schema")
    if sql:
        node = copy.deepcopy(sql_donor)
        G.set_(node, "sql", G.S(sql))
        G.remove(node, "sqlParser")
        G.set_(node, "sqlParser", G.B(False))
        G.set_(node, "selectedInfo", _selected(schema, table, False))
    elif table:
        node = copy.deepcopy(direct_donor)
        G.remove(node, "sql")
        G.set_(node, "selectedInfo", _selected(schema or default_schema, table, True))
    else:
        raise ValueError("data needs sql or table")

    columns = _columns(data)
    G.set_(node, "props", G.INFO(787, [("id", G.S(qid))]))
    G.set_(node, "ver", G.S("11.0"))
    G.set_(node, "releaseVer", G.S("11.0.6b"))
    G.set_(node, "ref", G.ASSETREF(16903, conn_path, conn_id))
    G.set_(node, "bcols", G.ARR(_bcols(columns, param_donor_bcol(sql_donor))))
    G.set_(node, "params", G.ARR(_params(data, param_donor, qpath, qid)))
    G.set_(node, "merge", G.B(True))
    G.set_(node, "srows", G.I(5000))
    return node, columns


def param_donor_bcol(node):
    b = G.get(node, "bcols")
    if b and b[0] == "arr" and b[1]:
        return b[1][0]
    raise ValueError("donor query has no bcols prototype")


def _read_donor_assets(donor_zip, names, theme_path=None, theme_raw=None):
    """Connection/theme/style bytes + props ids from the donor bundle.

    ``theme_path`` / ``theme_raw`` come from the project ``theme.json``: when
    given they replace the donor's own theme (theme asset bytes can come from a
    repo file, so the project theme is not tied to the donor jar).
    """
    theme_path = theme_path or THEME_PATH
    conns = {}
    for name, (path, cid) in CONNECTIONS.items():
        entry = _entry(names, "Query-16903-" + path)
        raw = donor_zip.read(entry)
        node = _parse(raw)
        props = G.get(node, "props")
        pid = G.val(G.get(props, "id")) if props and props[0] == "info" else cid
        conns[name] = {"path": path, "id": pid, "entry": entry, "raw": raw}

    theme_entry = "Theme-17408-" + theme_path
    if theme_raw is None:
        theme_entry = _entry(names, theme_entry)
        theme_raw = donor_zip.read(theme_entry)
    theme_node = _parse(theme_raw)
    theme_props = G.get(theme_node, "props")
    theme_id = G.val(G.get(theme_props, "id")) if theme_props and theme_props[0] == "info" else THEME_ID

    styles = []
    for n in names:
        if n.startswith("TableStyle-17920-"):
            node = _parse(donor_zip.read(n))
            props = G.get(node, "props")
            sid = G.val(G.get(props, "id")) if props and props[0] == "info" else None
            path = n.split("TableStyle-17920-", 1)[1]
            styles.append({"entry": n, "path": path, "id": sid, "raw": donor_zip.read(n)})
    return conns, theme_entry, theme_raw, theme_id, styles


def build11_jar(spec, out, donor_jar=None, bihome=None, folder=None):
    """Build a resource-deployment bundle from a spec. Returns a summary dict."""
    donor_jar = donor_jar or DEFAULT_DONOR
    bihome = bihome or DEFAULT_BIHOME11
    if not os.path.isdir(bihome):
        raise FileNotFoundError(
            "11.0 donor bihome missing: %s (run scripts/make_bihome11.py)" % bihome)
    if not os.path.exists(donor_jar):
        raise FileNotFoundError("donor resource-export jar missing: %s" % donor_jar)

    prev_profile = "11.0" if G.ASSETREF_IDX == 681 else "10.2"
    saved = (build.TPL_DIR, build.PARAM_DONOR_PAGE, build.COMBO_DONOR_PAGE,
             build.TAB_DONOR, filterbar.TPL_DIR, build.TABLE_PAGED_DEFAULT)
    G.set_version_profile("11.0")
    try:
        build.TPL_DIR = os.path.join(bihome, "templates")
        build.TAB_DONOR = os.path.join(
            bihome, "dashboard", "__Mobile_case_file__", "__Sales_data_analysis__.db")
        filterbar.TPL_DIR = os.path.join(bihome, "templates")
        build.PARAM_DONOR_PAGE = os.path.join(
            bihome, "dashboard", "__typical_function_demonstration_file__", "__filter_data_file__.db")
        build.COMBO_DONOR_PAGE = os.path.join(
            bihome, "dashboard", "__typical_function_demonstration_file__", "__chart_file__.db")
        build.TABLE_PAGED_DEFAULT = True

        data = dict(spec.get("data") or {})
        if data.get("mode") != "live":
            raise ValueError("build11 only supports data.mode='live'")
        page_name = spec["name"]
        pid = spec.get("id") or "%s_%d_32" % (page_name, int(time.time() * 1000))
        # 固定规则：11.0 工厂环境 → 外部导入/工厂/<板块>/<指标>_<yyyymmdd>；
        # 并与仓库内已有资源路径查重（冲突自动 _2/_3）。
        resource_folder, page_path = naming.resolve(
            folder or spec.get("resource_folder"), RS, page_name, spec=spec, profile="11")

        qitems = data.get("queries") or [data]
        if not isinstance(qitems, list) or not qitems:
            raise ValueError("data.queries must be a non-empty list")

        with zipfile.ZipFile(donor_jar) as z:
            names = z.namelist()
            sql_donor_entry = _entry(names, "Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工艺节拍/机加/工艺技术管理-工艺节拍-机加-总览")
            direct_donor_entry = _entry(names, "Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工艺节拍/机加/工位节拍")
            param_entry = _entry(names, "Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/P计划产能分析/发动机/发动机P计划产能分析_HE")
            sql_donor = _parse(z.read(sql_donor_entry))
            direct_donor = _parse(z.read(direct_donor_entry))
            param_query = _parse(z.read(param_entry))
            param_proto = G.get(param_query, "params")[1][0]
            _theme_cfg = theming.factory_theme()
            _theme_path = _theme_cfg.get("themePath") or THEME_PATH
            _theme_raw = None
            if _theme_cfg.get("themeFile"):
                with open(_theme_cfg["themeFile"], "rb") as _f:
                    _theme_raw = _f.read()
            conns, theme_entry, theme_raw, theme_id, styles = _read_donor_assets(
                z, names, theme_path=_theme_path, theme_raw=_theme_raw)
            meta_donor = _parse(z.read("metaInfo"))

        query_specs = []
        query_nodes = []
        qrefs = []
        query_columns = []
        column_types = []
        for index, item in enumerate(qitems):
            item = dict(item)
            qname = item.get("name") or (page_name + "查询%d" % (index + 1))
            qfolder = item.get("folder") or data.get("folder") or page_name
            qpath = "%s/%s/%s" % (DS, qfolder.strip("/"), qname)
            qid = str(uuid.uuid4())
            cname, (cpath, cid) = _connection(item.get("connection") or data.get("connection"))
            qnode, cols = make_query11(
                item, qpath, qid, cpath, cid,
                sql_donor, direct_donor, param_proto,
                default_schema=("YONGHONG" if cname == "永洪填报" else "ads_maf_xdl"))
            query_specs.append({"name": qname, "path": qpath, "id": qid,
                                "type": 16897, "connection": cname})
            query_nodes.append(qnode)
            query_columns.append(cols)
            qrefs.append(G.ASSETREF(16897, qpath, qid))
            column_types.append({c["name"]: c["type"] for c in cols})

        # Bundle only the connections the queries actually use.  The factory
        # resource export likewise omits the unused 永洪填报 connection when
        # every query points at 新动力.
        used_connections = {q["connection"] for q in query_specs}
        conns = {name: c for name, c in conns.items() if name in used_connections}

        # Validate against each selected query before writing a jar.  build_page
        # otherwise silently defaults a missing binding to string, or query 0.
        if len({q["path"] for q in query_specs}) != len(query_specs):
            raise ValueError("页面内多个查询使用了同一个查询资产路径")
        check_spec = copy.deepcopy(spec)
        if data.get("queries"):
            for item, query_spec in zip(check_spec["data"]["queries"], query_specs):
                item["name"] = query_spec["name"]
                item["folder"] = query_spec["path"].rsplit("/", 1)[0]
        bindings.check_elements(check_spec, column_types)
        for element in spec.get("elements", []):
            available = column_types[element.get("query", 0)]
            for condition in element.get("filters", []):
                field = condition.get("col")
                if field not in available:
                    raise ValueError(f'{element["name"]}: 过滤列 {field!r} 不在所选查询中')
                if condition.get("op", "eq") not in build.FILTER_OPS:
                    raise ValueError(f'{element["name"]}: 未知过滤运算符 {condition.get("op")!r}')

        spec = copy.deepcopy(spec)
        spec["theme"] = theme_id
        spec.setdefault("size", [1400, 780])
        query_name = qitems[0].get("name") or (page_name + "查询1")
        live = qrefs if len(qrefs) > 1 else qrefs[0]
        old_date_filter = build.DATE_FILTER
        build.DATE_FILTER = (13, 13, 91, True)   # Date (factory 11.0 shape)
        try:
            page_raw = build.build_page(spec, query_name, column_types, bihome, live=live)
        finally:
            build.DATE_FILTER = old_date_filter
        page = _parse(page_raw)
        props = G.get(page, "props")
        if props is not None and props[0] == "info":
            G.set_(props, "id", G.S(pid))
        G.set_(page, "ver", G.S("11.0"))
        if G.get(page, "releaseVer") is not None:
            G.set_(page, "releaseVer", G.S("11.0.6b"))
        G.set_(page, "themeId", G.S(theme_id))
        # 11.0: layoutType=1 means "use gridLayout"; free-layout pages use 0
        # and omit gridLayout.  build_page sets 1 unconditionally; leaving it
        # with a null gridLayout makes RTDashboard.resetDB NPE on open.
        G.set_(page, "layoutType", G.BY(0))
        G.set_(page, "gridLayout", ("null",))
        G.remove(page, "actionParameters")
        ut = G.get(page, "uniqueTheme")
        if ut is not None and ut[0] == "info":
            G.set_(ut, "ref", G.ASSETREF(17408, _theme_path, theme_id))
        # page parameter owners -> this page
        pnode = G.get(page, "params")
        if pnode and pnode[0] == "arr":
            for param in pnode[1]:
                G.set_(param, "owner", G.ASSETREF(16640, page_path, pid))
        # Real 11.0 live resource pages carry both Element/ and an empty
        # Dashboard/ folder under qryRoot; build_page's live path only creates
        # Element/.  Add the empty Dashboard folder to match the factory shape.
        qr = G.get(page, "qryRoot")
        if qr is not None and qr[0] == "info":
            children = G.map_dict(G.get(qr, "children"))
            if children is not None and "Dashboard" not in children:
                children["Dashboard"] = G.INFO(721, [
                    ("children", G.MAP_STD([])),
                    ("last", G.L(int(time.time() * 1000))),
                ])
                G.set_(qr, "children", G.MAP_STD(list(children.items())))
        page_raw = _ser(page)

        # metaInfo: copy the resource bundle's non-page maps
        info_map = G.get(meta_donor, "infoMap")
        warn = G.get(meta_donor, "warningMsgs")
        rename = G.get(meta_donor, "renameMap")
        dash_ref = (16640, page_path, pid)
        q_refs = [(16897, q["path"], q["id"]) for q in query_specs]
        theme_ref = (17408, _theme_path, theme_id)
        # The factory's own resource export lists theme/styles/connections/
        # queries BEFORE dashboards.  The deployment importer resolves assets in
        # this order; a dashboard placed first can be materialised before its
        # theme/queries and opens with a null elems map (RTDashboard NPE).
        infos = []
        infos.append(_asset_info(17408, _theme_path, theme_id, False, [dash_ref]))
        for s in styles:
            infos.append(_asset_info(17920, s["path"], s["id"], False, [dash_ref, theme_ref]))
        for name, c in conns.items():
            used = [q_ref for q_ref, spec_q in zip(q_refs, query_specs)
                    if spec_q["connection"] == name]
            infos.append(_asset_info(16903, c["path"], c["id"], False, used))
        for q in query_specs:
            infos.append(_asset_info(16897, q["path"], q["id"], False, [dash_ref]))
        infos.append(_asset_info(16640, page_path, pid, True, []))
        meta_out = _ser(G.INFO(I_META_INFO, [
            ("jname", G.S(resource_folder.strip("/").split("/")[-1] or page_name)),
            ("over", G.B(False)),
            ("desc", G.S("")),
            ("ptype", G.S("z")),
            ("infos", G.ARR(infos)),
            ("infoMap", copy.deepcopy(info_map) if info_map is not None else G.MAP_STD([])),
            ("warningMsgs", copy.deepcopy(warn) if warn is not None else G.ARR([])),
            ("renameMap", copy.deepcopy(rename) if rename is not None else G.MAP_STD([])),
        ]))

        # Entry order mirrors the factory resource export: theme -> styles ->
        # connections -> queries -> dashboard.  The deployment importer walks
        # the zip in order; a dashboard before its dependencies can be opened
        # with a null elems map (RTDashboard NPE).
        out_entries = [("metaInfo", meta_out)]
        out_entries.append((theme_entry, theme_raw))
        for s in styles:
            out_entries.append((s["entry"], s["raw"]))
        for name, c in conns.items():
            out_entries.append((c["entry"], c["raw"]))
        for q, raw in zip(query_specs, query_nodes):
            out_entries.append(("Query-16897-%s" % q["path"], _ser(raw)))
        out_entries.append(("Dashboard-16640-%s" % page_path, page_raw))

        os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            for entry_name, raw in out_entries:
                info = zipfile.ZipInfo(entry_name, date_time=time.localtime()[:6])
                info.compress_type = zipfile.ZIP_DEFLATED
                info.flag_bits |= 0x800
                info.external_attr = 0o600 << 16
                zf.writestr(info, raw)
        with zipfile.ZipFile(out) as zf:
            for entry_name in zf.namelist():
                _parse(zf.read(entry_name))

        try:
            naming.record(page_path, spec)
        except Exception:
            pass
        return {
            "out": out,
            "format": "resource",
            "page": page_name,
            "page_id": pid,
            "page_path": page_path,
            "resource_folder": resource_folder,
            "queries": query_specs,
            "query": query_specs[0]["path"],
            "query_id": query_specs[0]["id"],
            "connections": [c["path"] for c in conns.values()],
            "columns": query_columns[0] if len(query_columns) == 1 else query_columns,
            "elements": [e["name"] for e in spec.get("elements", [])],
            "theme": _theme_path,
            "styles": len(styles),
            "entries": [e for e, _ in out_entries],
            "self_check": "ok",
        }
    finally:
        (build.TPL_DIR, build.PARAM_DONOR_PAGE, build.COMBO_DONOR_PAGE,
         build.TAB_DONOR, filterbar.TPL_DIR, build.TABLE_PAGED_DEFAULT) = saved
        G.set_version_profile(prev_profile)
