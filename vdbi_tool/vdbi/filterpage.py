"""生成「带画布筛选面板」的页面（DBTabLayout + FilterListElem 配方）。

为什么需要这个模块
------------------
产品里普通报表页用 ``g5.db.layout.DBGridLayout``，而「自由布局 / 画布筛选」
页面必须用 ``g5.db.layout.DBTabLayout``（内部放一个 ``MultiTabElem``，
其 ``MultiTabModel.tab`` 是 ``g5.db.layout.TabInfo``）。二者的序列化结构
不能互换：把 DBTabLayout 换成 DBGridLayout 后服务端在 OpenPage 时会抛
``ClassCastException 110099999``。

最稳的生成方式不是从零拼页面，而是以产品自带的

    <bihome>/dashboard/__typical_function_demonstration_file__/__global_filter_file__.db

为骨架（它就是「全局筛选」示例页，59 个顶层字段齐全：layout/page/params/
aAction/evAction/filterArea*/commitType...），只替换其中 4 个顶层字段：

    elems             → 自己的元素 + N 个 FilterListElem
    filterAreaElems   → 筛选面板里的元素名（顺序即面板顺序）
    gridLayout        → 骨架里的 DBTabLayout，只改 TabInfo.tabs / titles
    qryRoot           → 每个元素一条 /Element/<name>.element（InfoFile #722）

其余顶层字段原样保留，这是已在真实服务端「apply 请求会发」的最小改动配方
（参见 ``__template__/型砂分析T_95278210_32/型砂分析T.db``）。

本模块只做结构生成，不联网、不执行 SQL；``live_queries`` 描述的是**已经部署
在服务端**的查询资产（AssetRef type 16897），页面只按路径/assetId 引用它们。

顶层 entries 的替换一律按用户验证过的写法::

    entries = [(k, v) for k, v in entries if k not in REPLACED] + [...]

不要用 ``G.set_`` 作用在临时包装节点上（不会进入最终写出的 entries）。
"""
from __future__ import annotations

import copy
import os
import time
import uuid
import zipfile

from . import build as B
from . import g5io as G
from . import png

# 页面本体（g5.db.Dashboard）的短索引
I_DASHBOARD = 199
# FilterListElem：筛选面板里的「下拉多选」控件
I_FILTERLIST_ELEM = 204

TAB_KEY = "_TAB_LAYOUT_"
TAB_LAYOUT_CLASS = "g5.db.layout.DBTabLayout"

FILTER_KINDS = ("filterlist",)
DEFAULT_TAB_LABEL = "页签"
DEFAULT_SIZE = (1400, 900)
DEFAULT_FILTER_SIZE = (240, 150)
DEFAULT_FILTER_POS = (24, 61)
FILTER_ROW_STEP = 164
ELEMENT_DEPTH_START = 203
ELEMENT_DEPTH_STEP = 3

# 顶层字段：这些由本模块重写，其余原样继承骨架
# 注意 usize 只有在 spec["usize"] is False 时才保持骨架原样（骨架没有该字段）
REPLACED_KEYS = ("elems", "filterAreaElems", "gridLayout", "qryRoot", "usize")

SKELETON_REL = ("dashboard", "__typical_function_demonstration_file__",
                "__global_filter_file__.db")


class FilterPageError(ValueError):
    """spec 不合法 / 骨架不可用时抛出。"""


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _deep(node):
    return copy.deepcopy(node)


def _now_ms() -> int:
    return int(time.time() * 1000)


def skeleton_path(bihome=None, path=None) -> str:
    """骨架 .db 的绝对路径；*path* 直接指定时优先。"""
    if path:
        return os.path.abspath(os.path.expanduser(str(path)))
    home = bihome or B.DEFAULT_BIHOME
    return os.path.join(home, *SKELETON_REL)


def _load_skeleton(bihome=None, path=None):
    """读取并校验骨架，返回 ``(entries, tab_info, filter_donors)``。"""
    p = skeleton_path(bihome, path)
    if not os.path.isfile(p):
        raise FilterPageError("找不到画布筛选骨架文件: %s" % p)
    with open(p, "rb") as fh:
        entries = G.decode_db(fh.read())
    if not isinstance(entries, list) or not entries:
        raise FilterPageError("骨架文件不是合法的 .db: %s" % p)
    top = dict(entries)

    gl = top.get("gridLayout")
    if gl is None:
        raise FilterPageError("骨架缺少 gridLayout: %s" % p)
    cls = G.cls_of(gl)
    if cls != TAB_LAYOUT_CLASS:
        raise FilterPageError(
            "骨架的 gridLayout 是 %s，必须是 %s（换成 DBGridLayout 会触发 "
            "ClassCastException 110099999）" % (cls, TAB_LAYOUT_CLASS))

    tab = _tab_info(gl)
    if tab is None:
        raise FilterPageError("骨架 gridLayout 里没有 %s 的 TabInfo" % TAB_KEY)

    # 注意：DBTabLayout.elems 里只有 _TAB_LAYOUT_ 一项；元素都在顶层 elems 里
    top_elems = G.map_dict(top.get("elems")) or {}
    donors = [(name, node) for name, node in top_elems.items()
              if G.is_info(node, I_FILTERLIST_ELEM)]
    if not donors:
        raise FilterPageError("骨架的顶层 elems 里没有可复用的 FilterListElem 模板")
    return entries, tab, donors


def _tab_info(grid_layout):
    """gridLayout.elems['_TAB_LAYOUT_'].model.tab"""
    elems = G.map_dict(G.get(grid_layout, "elems")) or {}
    mte = elems.get(TAB_KEY)
    if mte is None:
        return None
    model = G.get(mte, "model")
    if model is None:
        return None
    return G.get(model, "tab")


# --------------------------------------------------------------------------
# live queries
# --------------------------------------------------------------------------
def _query_columns(d: dict) -> dict:
    cols = d.get("columns")
    if not cols:
        return {}
    if isinstance(cols, dict):
        return {str(k): (str(v) if v else "string") for k, v in cols.items()}
    out = {}
    for item in cols:
        if isinstance(item, str):
            out[item] = "string"
        elif isinstance(item, dict):
            nm = item.get("name")
            if nm:
                out[str(nm)] = str(item.get("type") or item.get("logical") or "string")
    return out


def _normalise_query(item, index=0):
    """把一条 live query 描述规范成 dict(ref/path/name/columns/...)。"""
    if isinstance(item, str):
        item = {"path": item}
    elif item and isinstance(item, tuple) and item[0] == "assetref":
        item = {"ref": item}
    elif not isinstance(item, dict):
        raise FilterPageError("live_queries[%d] 不支持的类型: %r" % (index, type(item)))

    d = dict(item)
    ref = d.get("ref")
    if ref is not None and not (isinstance(ref, tuple) and ref and ref[0] == "assetref"):
        raise FilterPageError("live_queries[%d]['ref'] 必须是 g5io.ASSETREF()" % index)

    path = d.get("path") or d.get("qpath")
    if not path and ref is not None:
        path = ref[1].get("path")
    if not path:
        folder = d.get("folder")
        name = d.get("name") or d.get("query") or d.get("qname")
        if folder and name:
            path = "%s/%s" % (str(folder).strip("/"), str(name).strip("/"))
        elif name:
            path = str(name)
    if not path:
        raise FilterPageError(
            "live_queries[%d] 缺少 path/name（引用已部署的查询资产，需要 "
            "'<folder>/<name>' 或 assetId）" % index)
    path = str(path).strip("/")
    name = d.get("name") or path.rsplit("/", 1)[-1]
    asset_id = d.get("assetId") or d.get("asset_id") or d.get("id")
    if asset_id is None and ref is not None:
        asset_id = ref[1].get("assetId")
    if ref is None:
        ref = G.ASSETREF(16897, path, asset_id)
    d.update({"ref": ref, "path": path, "name": name,
              "assetId": asset_id, "columns": _query_columns(d)})
    return d


def normalise_live_queries(live_queries) -> list:
    """接受 None / 单个 dict / dict 映射 / str / list，返回规范列表。"""
    if live_queries is None:
        return []
    if isinstance(live_queries, str) or (
            isinstance(live_queries, tuple) and live_queries
            and live_queries[0] == "assetref"):
        return [_normalise_query(live_queries, 0)]
    if isinstance(live_queries, dict):
        if any(k in live_queries for k in ("path", "qpath", "ref", "name",
                                           "folder", "assetId", "asset_id", "sql")):
            return [_normalise_query(live_queries, 0)]
        # {name: spec} 形式
        return [_normalise_query(dict(v, name=k) if isinstance(v, dict) else v, i)
                for i, (k, v) in enumerate(live_queries.items())]
    if isinstance(live_queries, (list, tuple)):
        return [_normalise_query(q, i) for i, q in enumerate(live_queries)]
    raise FilterPageError("live_queries 不支持的类型: %r" % type(live_queries))


def _resolve_query(item, queries, index):
    """元素上的 query 选择器：下标 / 查询名 / 路径。"""
    sel = item.get("query")
    if sel is None:
        if not queries:
            raise FilterPageError("元素 %r 需要 query，但 live_queries 为空"
                                  % item.get("name"))
        return queries[0]
    if isinstance(sel, int):
        if not 0 <= sel < len(queries):
            raise FilterPageError("元素 %r 的 query 下标越界: %s"
                                  % (item.get("name"), sel))
        return queries[sel]
    if isinstance(sel, dict):
        return _normalise_query(sel, index)
    text = str(sel)
    for q in queries:
        if text in (q["name"], q["path"]):
            return q
    raise FilterPageError("元素 %r 引用了未知查询 %r（可用: %s）"
                          % (item.get("name"), text,
                             ", ".join(q["name"] for q in queries) or "无"))


# --------------------------------------------------------------------------
# elements
# --------------------------------------------------------------------------
def _element_specs(spec):
    """收集元素 spec：顶层 elements，再按页签顺序补 dict 形式的元素。"""
    out = []
    seen = set()

    def push(item, where):
        if isinstance(item, str):
            raise FilterPageError("%s 里的元素必须是 dict（收到字符串 %r）"
                                  % (where, item))
        if not isinstance(item, dict):
            raise FilterPageError("%s 里的元素必须是 dict: %r" % (where, item))
        name = item.get("name")
        if not name:
            raise FilterPageError("%s 里有元素缺少 name: %r" % (where, item))
        name = str(name)
        if name in seen:
            raise FilterPageError("元素名重复: %s" % name)
        seen.add(name)
        out.append(item)

    for item in spec.get("elements") or []:
        push(item, "elements")
    for tab in spec.get("tabs") or []:
        for item in (tab or {}).get("elements") or []:
            if isinstance(item, dict):
                push(item, "tabs[%r]" % (tab or {}).get("label"))
    return out


def _build_elements(spec, queries, bihome):
    """构造页面元素，返回 ([(name, node)], column_types)。

    直接复用 :mod:`vdbi.build` 的 ``make_element``，其中 make_table /
    make_chart / make_text 的产物都已验证能在产品里渲染。
    """
    column_types = dict(spec.get("column_types") or {})
    for q in queries:
        for k, v in (q.get("columns") or {}).items():
            column_types.setdefault(k, v)

    items, elems = _element_specs(spec), []
    for idx, item in enumerate(items):
        kind = str(item.get("kind") or item.get("chart") or "table").lower()
        item = dict(item)
        name = str(item["name"])
        if kind == "text":
            node = B.make_text(item, bihome)
        else:
            q = _resolve_query(item, queries, idx)
            qref = q["ref"]
            node = B.make_element(item, qref, column_types, bihome)
        model = G.get(node, "model")
        if model is None:
            raise FilterPageError("元素 %r 没有 model，构造失败" % name)
        # 模板里的元素 id 会被反复克隆；页面内每条元素给一个新的 uuid（与已
        # 验证的 型砂分析T.db 一致：标题/明细表的 id 都不是模板 id）
        if G.get(node, "id") is not None:
            G.set_(node, "id", G.S(str(uuid.uuid4())))
        elems.append((name, node))
    return elems, column_types


# --------------------------------------------------------------------------
# filters
# --------------------------------------------------------------------------
def _filter_name(item, index):
    return str(item.get("name") or "listFilter%d" % (index + 1))


def _build_filters(spec, queries, column_types, donors, bihome):
    """克隆骨架 FilterListElem，改写 title / fqinfo.col / fqinfo.src。"""
    specs = spec.get("filters") or []
    out = []
    used = set()
    used_ids = set()
    for index, item in enumerate(specs):
        if not isinstance(item, dict):
            raise FilterPageError("filters[%d] 必须是 dict" % index)
        kind = str(item.get("kind") or item.get("filter") or "filterlist").lower()
        if kind not in FILTER_KINDS:
            raise FilterPageError(
                "filters[%d] 的 kind=%r 暂不支持（骨架里的 FilterListElem 只对应 "
                "filterlist）" % (index, kind))
        col = item.get("col") or item.get("column")
        if not col:
            raise FilterPageError("filters[%d] 缺少 col（要绑定的列名）" % index)
        col = str(col)
        dname, donor = donors[index % len(donors)]
        node = _deep(donor)
        node_id = G.get(node, "id")
        if node_id is not None and node_id[1] in used_ids:
            # 超过 3 个筛选时模板会循环，重复 id 换成新的
            node_id = G.S(str(uuid.uuid4()))
            G.set_(node, "id", node_id)
        if node_id is not None:
            used_ids.add(node_id[1])
        model = G.get(node, "model")
        if model is None:
            raise FilterPageError("筛选模板 %r 没有 model" % dname)
        name = _filter_name(item, index)
        if name in used:
            raise FilterPageError("筛选元素名重复: %s" % name)
        used.add(name)

        G.set_(model, "name", G.S(name))
        title = item.get("title") or item.get("label") or col
        if G.get(model, "title") is not None:
            G.set_(model, "title", G.S(str(title)))
        G.set_(model, "showTitle", G.B(bool(item.get("show_title", True))))
        G.set_(model, "visible", G.B(True))

        holder = G.get(model, "fqinfo")
        if holder is None:
            raise FilterPageError("筛选模板 %r 缺少 fqinfo" % dname)
        q = _resolve_query(dict(item, name=name), queries, index)
        G.set_(holder, "src", _deep(q["ref"]))
        B._rename_cols(holder, col, column_types.get(col, "string"))

        attrs = G.get(model, "attrs")
        if attrs is not None:
            G.set_(attrs, "submit", G.B(True))
            if item.get("show_select_all") is not None:
                G.set_(attrs, "isShowSelectAll", G.B(bool(item["show_select_all"])))

        size = item.get("size") or list(DEFAULT_FILTER_SIZE)
        pos = item.get("pos") or [DEFAULT_FILTER_POS[0],
                                  DEFAULT_FILTER_POS[1] + index * FILTER_ROW_STEP]
        B._place_filter(node, {"name": name, "pos": list(pos), "size": list(size)})
        out.append((name, node))
    return out


# --------------------------------------------------------------------------
# tabs
# --------------------------------------------------------------------------
def _normalise_tabs(spec, element_names, filter_names):
    tabs = spec.get("tabs") or []
    if not tabs:
        label = str(spec.get("tab_label") or DEFAULT_TAB_LABEL)
        names = [n for n in element_names if n not in filter_names]
        return [(label, names or list(element_names))]

    out, order = {}, []
    known = set(element_names)
    for i, tab in enumerate(tabs):
        if not isinstance(tab, dict):
            raise FilterPageError("tabs[%d] 必须是 dict" % i)
        label = str(tab.get("label") or tab.get("title") or "页签%d" % (i + 1))
        raw = tab.get("elements")
        if raw is None:
            raw = tab.get("subs") or []
        if isinstance(raw, str):
            raw = [raw]
        names = []
        for n in raw:
            if isinstance(n, dict):
                n = n.get("name")
            n = str(n)
            if n not in known:
                raise FilterPageError(
                    "tabs[%r] 引用了不存在的元素 %r（可用: %s）"
                    % (label, n, ", ".join(element_names)))
            names.append(n)
        if label in out:
            out[label].extend(n for n in names if n not in out[label])
        else:
            out[label] = names
            order.append(label)
    return [(label, out[label]) for label in order]


def _apply_tabs(grid_layout, tabs):
    """只改 TabInfo 的 tabs / titles，保留骨架里 DBTabLayout 的其他一切。"""
    tab = _tab_info(grid_layout)
    if tab is None:
        raise FilterPageError("gridLayout 缺少 TabInfo")
    G.set_(tab, "tabs", G.MAP_STD([(label, G.ARR([G.S(n) for n in names]))
                                   for label, names in tabs]))
    G.set_(tab, "titles", G.ARR([G.S(label) for label, _names in tabs]))
    return tab


# --------------------------------------------------------------------------
# qryRoot (每个元素一条 InfoFile)
# --------------------------------------------------------------------------
def _build_qry_root(element_names, ts):
    children = G.MAP_STD([
        ("Element", G.INFO(B.I_INFO_FOLDER, [(
            "children",
            G.MAP_STD([(n + ".element",
                        G.INFO(B.I_INFO_FILE, [("changeTS", G.L(ts))]))
                       for n in element_names]))])),
        ("Dashboard", G.INFO(B.I_INFO_FOLDER, [
            ("last", G.L(ts)), ("children", G.MAP_STD([]))])),
    ])
    return G.INFO(B.I_INFO_FOLDER, [("last", G.L(ts)), ("children", children)])


def _apply_props(entries, spec):
    """可选用户/时间戳覆盖（默认原样继承骨架）。"""
    overrides = spec.get("props")
    if not isinstance(overrides, dict):
        return
    props = dict(entries).get("props")
    if props is None:
        return
    for key, value in overrides.items():
        if isinstance(value, bool):
            node = G.B(value)
        elif isinstance(value, int):
            node = G.L(value)
        else:
            node = G.S(str(value))
        G.set_(props, key, node)


# --------------------------------------------------------------------------
# self-check
# --------------------------------------------------------------------------
def _check(entries, element_names, filter_names, tabs, filter_cols):
    problems = []
    top = dict(entries)
    gl = top.get("gridLayout")
    if G.cls_of(gl) != TAB_LAYOUT_CLASS:
        problems.append("gridLayout 不是 %s（会抛 ClassCastException 110099999）"
                        % TAB_LAYOUT_CLASS)
    tab = _tab_info(gl)
    if tab is None:
        problems.append("缺少 TabInfo")
    else:
        got_tabs = G.map_dict(G.get(tab, "tabs"))
        if got_tabs is None:
            problems.append("TabInfo.tabs 不是标准 map")
        else:
            expect = {label: list(names) for label, names in tabs}
            got = {k: [G.to_py(x) if x[0] != "str" else x[1] for x in v[1]]
                   for k, v in got_tabs.items()}
            if got != expect:
                problems.append("TabInfo.tabs 与 spec 不一致: %r != %r" % (got, expect))
        titles = G.get(tab, "titles")
        got_titles = [x[1] if x[0] == "str" else None for x in titles[1]] \
            if titles is not None and titles[0] == "arr" else None
        if got_titles != [label for label, _ in tabs]:
            problems.append("TabInfo.titles 与 spec 不一致: %r" % (got_titles,))

    elems = G.map_dict(top.get("elems")) or {}
    want = list(element_names)
    missing = [n for n in want if n not in elems]
    if missing:
        problems.append("elems 缺少元素: %s" % ", ".join(missing))
    got_filters = [n for n, node in elems.items() if G.is_info(node, I_FILTERLIST_ELEM)]
    if len(got_filters) != len(filter_names):
        problems.append("FilterListElem 数量 %d != %d"
                        % (len(got_filters), len(filter_names)))
    area = top.get("filterAreaElems")
    got_area = [x[1] if x[0] == "str" else None for x in area[1]] \
        if area is not None and area[0] == "arr" else None
    if got_area != list(filter_names):
        problems.append("filterAreaElems=%r != %r" % (got_area, list(filter_names)))
    for name in filter_names:
        node = elems.get(name)
        if node is None:
            continue
        model = G.get(node, "model")
        holder = G.get(model, "fqinfo") if model is not None else None
        col = _colinfo_name(holder)
        spec_col = filter_cols.get(name)
        if spec_col is not None and col != str(spec_col):
            problems.append("筛选 %s 绑定列 %r != %r" % (name, col, spec_col))
    return problems


def _colinfo_name(holder):
    """从 fqinfo.col.col(#8 ColInfo) 里取列名。"""
    col = G.get(holder, "col") if holder is not None else None
    inner = G.get(col, "col") if col is not None else None
    nm = G.get(inner, "name") if inner is not None else None
    return nm[1] if nm is not None and nm[0] == "str" else None


# --------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------
def _default_db_path(spec, name, page_id, bihome):
    out = spec.get("out")
    if out:
        out = os.path.abspath(os.path.expanduser(str(out)))
        if out.endswith(".db"):
            return out
        return os.path.join(out, "%s.db" % name)
    home = bihome or B.DEFAULT_BIHOME
    return os.path.join(home, "dashboard", "__template__", page_id, "%s.db" % name)


def _write_zip(path, entries):
    """与 build.build_jar 相同的 zip 写法（UTF-8 名 + 0600 + DEFLATED）。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc, data in entries:
            info = zipfile.ZipInfo(arc, date_time=time.localtime()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.flag_bits |= 0x800  # UTF-8 文件名
            info.external_attr = 0o600 << 16
            zf.writestr(info, data)


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------
def build_filter_page(spec, bihome=None, live_queries=None, jar_path=None) -> dict:
    """生成带画布筛选面板的页面，返回生成结果（含 .db 路径与自检问题）。

    spec::

        {
          "name": "型砂分析",
          "size": [1600, 900],
          "out": "/tmp/x/型砂分析.db",        # 可选；默认写进 bihome
          "tab_label": "页签",                 # 无 tabs 时的单页签名
          "column_types": {"数值": "number"}, # 可选，覆盖列类型
          "elements": [
            {"kind": "text", "name": "标题", "pos": [300, 20],
             "size": [300, 34], "text": "型砂分析"},
            {"kind": "table", "name": "明细表", "pos": [300, 70],
             "size": [1250, 700], "title": "滚动表格",
             "cols": ["生产线", "检测类型", "检测时间"]},
          ],
          "tabs": [{"label": "型砂明细", "elements": ["标题", "明细表"]}],
          "filters": [
            {"kind": "filterlist", "title": "铸造产线", "col": "生产线",
             "query": 0, "pos": [24, 67], "size": [240, 150]},
            ...
          ],
        }

    live_queries 描述**已部署**的查询（AssetRef type 16897），接受单个 dict、
    dict 列表或 ``{"<name>": {...}}`` 映射；每个元素可用 ``query`` 指定下载。

    画布尺寸默认取 ``spec["size"]`` 写进顶层 ``usize``；若想和已验证的最小
    克隆配方逐字节保持一致（骨架/``型砂分析T.db`` 都没有 usize），传
    ``spec["usize"] = False`` 即可省略，或传 ``[w, h]`` 显式指定。

    jar_path 非空时额外打包 jar：``metaInfo`` + ``template_path/<pageId>.png``
    + ``Dashboard-16640-__template__/<pageId>/<name>``（不含查询条目——查询
    已在服务端，导入后服务端会重绑 assetId）。
    """
    if not isinstance(spec, dict):
        raise FilterPageError("spec 必须是 dict")
    name = spec.get("name")
    if not name:
        raise FilterPageError("spec 缺少 name")
    name = str(name)
    size = list(spec.get("size") or DEFAULT_SIZE)
    if len(size) != 2:
        raise FilterPageError("spec['size'] 必须是 [width, height]")
    width, height = int(size[0]), int(size[1])
    if width <= 0:
        raise FilterPageError("spec['size'] 宽度必须 > 0")

    home = bihome or B.DEFAULT_BIHOME
    queries = normalise_live_queries(live_queries)
    entries, _tab, donors = _load_skeleton(home, spec.get("skeleton"))

    elems, column_types = _build_elements(spec, queries, home)
    filters = _build_filters(spec, queries, column_types, donors, home)

    element_names = [n for n, _ in elems]
    filter_names = [n for n, _ in filters]
    all_elems = elems + filters
    all_names = element_names + filter_names
    if len(set(all_names)) != len(all_names):
        raise FilterPageError("元素名与筛选元素名冲突")
    for i, (n, node) in enumerate(all_elems):
        G.set_(G.get(node, "model"), "depth",
               G.SH(ELEMENT_DEPTH_START + i * ELEMENT_DEPTH_STEP))

    tabs = _normalise_tabs(spec, all_names, filter_names)
    top = dict(entries)
    grid_layout = _deep(top["gridLayout"])
    _apply_tabs(grid_layout, tabs)
    qry_root = _build_qry_root(all_names, _now_ms())

    # 关键：整段替换顶层 entries（G.set_ 作用在临时包装节点上无效）
    kept = [(k, v) for k, v in entries if k not in REPLACED_KEYS]
    new_entries = list(kept) + [
        ("gridLayout", grid_layout),
        ("qryRoot", qry_root),
        ("elems", G.MAP_STD(all_elems)),
        ("filterAreaElems", G.ARR([G.S(n) for n in filter_names])),
    ]
    usize = spec.get("usize", True)
    if usize is not False:
        if isinstance(usize, (list, tuple)) and len(usize) == 2:
            canvas = G.DIM(int(usize[0]), int(usize[1]))
        else:
            canvas = G.DIM(width, height if height > 0 else -1)
        new_entries.append(("usize", canvas))
    # 可选：覆盖 props（dict(new_entries) 里保存的是节点引用，改的是同一对象）
    _apply_props(new_entries, spec)

    page_id = str(spec.get("id") or B.page_id_for(name))
    db_bytes = G.encode_db(new_entries)
    db_path = _default_db_path(spec, name, page_id, home)
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    with open(db_path, "wb") as fh:
        fh.write(db_bytes)

    # 读回自检（与测试同一个标准）
    with open(db_path, "rb") as fh:
        back = G.decode_db(fh.read())
    filter_cols = {_filter_name(item, i): str(item.get("col") or item.get("column"))
                   for i, item in enumerate(spec.get("filters") or [])}
    problems = _check(back, element_names, filter_names, tabs, filter_cols)

    page_bytes = G.serialize(G.INFO(I_DASHBOARD, new_entries))
    jar_out = None
    if jar_path:
        jar_out = os.path.abspath(os.path.expanduser(str(jar_path)))
        meta = _build_meta(name, page_id, width, height, spec)
        image = png.solid(max(32, width // 4), max(32, height // 4))
        _write_zip(jar_out, [
            ("metaInfo", meta),
            ("template_path/%s.png" % page_id, image),
            ("Dashboard-16640-__template__/%s/%s" % (page_id, name), page_bytes),
        ])

    return {
        "db": db_path,
        "jar": jar_out,
        "page_id": page_id,
        "name": name,
        "size": [width, height],
        "elements": {n: G.cls_of(node) for n, node in all_elems},
        "tabs": {label: list(names) for label, names in tabs},
        "filters": filter_names,
        "queries": [q["path"] for q in queries],
        "db_bytes": len(db_bytes),
        "page_bytes": len(page_bytes),
        "ok": not problems,
        "problems": problems,
    }


def _build_meta(name, page_id, width, height, spec):
    """metaInfo：沿用 build.build_meta，layoutType 改成 2（自由布局页）。"""
    meta = G.parse(B.build_meta(
        name, page_id, width, height,
        user=str(spec.get("user") or "admin")))
    info = G.map_dict(G.get(meta, "infoMap")).get("info")
    if info is not None and G.get(info, "layoutType") is not None:
        G.set_(info, "layoutType", G.BY(2))
    return G.serialize(meta)
