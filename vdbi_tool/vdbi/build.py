"""Build vividime (永洪 BI / Yonghong) dashboard ``.jar`` files from a JSON spec.

The binary format is documented in ``docs/FORMAT.md``.  Everything here was
derived from the shipped artifacts:

* ``报告页面/发动机节拍详细数据.jar``  – a real page exported by the product
* ``<bihome>/dashboard/__component__/*`` – the product's own element library
* ``product.jar`` (g5.*) – the server implementation

A generated jar has exactly three entries, in this order::

    metaInfo
    template_path/<pageId>.png
    Dashboard-16640-__template__/<pageId>/<pageName>

The page body embeds its own query snapshots (``qryRoot``), so the jar renders
without any database connection – that is precisely how the product exports
"template" jars.
"""
from __future__ import annotations

import copy
import datetime
import glob
import json
import os
import time
import uuid
import zlib
from sys import float_info

from . import g5io as G
from . import bindings, filterbar, png, query, theming

HERE = os.path.dirname(os.path.abspath(__file__))
TPL_DIR = os.path.join(HERE, "templates")

DEFAULT_BIHOME = "/Applications/vividimeBI/vividime/bihome"

# --------------------------------------------------------------------------
# class indexes (short tags stored in the stream)
# --------------------------------------------------------------------------
I_DASHBOARD = 199
I_TABLE_ELEM = 202
I_CHART_ELEM = 208
I_COLINFO = 8
I_MEASURE = 546   # g5.db.chart.ChartMeasureCol
I_ASSET_PROPS = 787
I_ASSET_REF = 670
I_INFO_FILE = 722
I_INFO_FOLDER = 721
I_INFO_DATA = 709
I_META_INFO = 1151
I_ASSET_INFO = 1150
I_QRY_ACCESS = 1101
I_QRY_META = 1129

# --------------------------------------------------------------------------
# chart types (g5.chart.CConstants); the chart kind lives in MarkCol.mtype
# --------------------------------------------------------------------------
MTYPE = {
    "bar": 1,
    "bar_3d": 257,
    "stack_bar": 513,
    "stack_bar_3d": 769,
    "line": 2,
    "stack_line": 514,
    "area": 8,
    "stack_area": 520,
    "pie": 528,
    "pie_3d": 784,
    "point": 540,
    "scatter": 540,
}

# aggregation tokens (g5.meta.t.impl.*)
AGG = {
    "sum": 30,
    "count": 53,
    "avg": 59,
    "dcount": 60,
    "max": 61,
    "min": 62,
    "none": 64,
}

# logical type -> (dimension?, dtype, db_type)
DTYPE = {
    "string": (True, 2, 12),
    "int": (True, 11, -5),
    "number": (False, 5, 3),
    "double": (False, 5, 3),
    "bool": (True, 3, -7),
    "date": (True, 12, 93),
    "timestamp": (True, 12, 93),
}

# element template directories shipped with the product
# All cartesian/pie charts share one element skeleton: the *chart type* is a
# single short (``ChartQInfo.mtype`` + every ``SingleMarkCol.mtype``), so the
# generic multi-series bar template is the safest prototype for every kind.
CHART_TEMPLATE = "__Light_Vertical Group Bar Chart__*"

TEMPLATES = {
    "chart": CHART_TEMPLATE,
    "table": "__Light_Scroll Table__*",
    "text": "__Blue_Subtitle1__*",
    "image": "__Blue_Background1__*",
}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def deep(node):
    """Deep-copy an AST node."""
    return copy.deepcopy(node)


def now_ms() -> int:
    return int(time.time() * 1000)


def _component_path(pattern: str, bihome: str) -> str:
    root = os.path.join(bihome, "dashboard", "__component__")
    hits = sorted(glob.glob(os.path.join(root, pattern, "*.db")))
    if not hits:
        raise FileNotFoundError("component template not found: %s under %s" % (pattern, root))
    return hits[0]


#: element template directory per chart ``mtype``.  Using a template that was
#: authored for the same chart type keeps its option classes (``mopt``), axis
#: defaults and title layout consistent with what the renderer expects.
#: the element template used purely as a *binding* donor (chart dim/measure
#: node shapes), picked because it carries one of each standard slot.
BINDING_TEMPLATE = "__Light_Vertical Group Bar Chart__*"

CHART_TEMPLATES = {
    1: "__Light_Multi Series Bar Chart__*",
    2: "__Light_Bar Line Chart2__*",
    8: "__Light_KPI Card5__*",       # placeholder: only light area template family
    513: "__Light_Multi Beautify Bar__*",
    520: "__Dark_Area chart with target line__*",
    528: "__Light_Group Pie Chart__*",
    544: "__Light_Circular Progress__*",
    769: "__Light_Multi Beautify 3D Bar__*",
}


def _binding_protos(bihome: str = DEFAULT_BIHOME):
    """Deep copies of the canonical ChartDimCol / SingleMarkCol nodes."""
    path = _component_path(BINDING_TEMPLATE, bihome)
    root = G.INFO(0, G.decode_db(open(path, "rb").read()))
    els = G.map_dict(G.get(root, "elems")) or {}
    _n, el = list(els.items())[0]
    qi = G.get(G.get(el, "model"), "qinfos")[1][0]
    xp = deep(G.get(qi, "xcols")[1][0])
    yp = deep(G.get(qi, "ycols")[1][0])
    return xp, yp


def load_element(kind: str, bihome: str = DEFAULT_BIHOME, mtype: int | None = None):
    """Load the first element of a product element template."""
    pattern = TEMPLATES.get(kind) or kind
    if kind == "chart" and mtype in CHART_TEMPLATES:
        pattern = CHART_TEMPLATES[mtype]
    path = _component_path(pattern, bihome)
    entries = G.decode_db(open(path, "rb").read())
    elems = G.map_dict(dict(entries).get("elems"))
    if not elems:
        raise ValueError("template has no element: " + path)
    _name, node = list(elems.items())[0]
    return deep(node)


def colinfo(name: str, logical: str = "string", sort_cls: str | None = None):
    """Build a #8 ColInfo node in the field order the server writes."""
    dim, dtype, db_type = DTYPE[logical]
    pairs = [
        ("db_type", G.I(db_type)),
        ("frags", G.BY(-1)),
        ("isAdvance", G.B(False)),
        ("name", G.S(name)),
        ("dtype", G.BY(dtype)),
        ("dim", G.B(dim)),
    ]
    if sort_cls is not None:
        pairs.append(("sortCls", G.S(sort_cls)))
    return G.INFO(I_COLINFO, pairs)


def _ensure_colinfo(parent, name: str, logical: str, insert_first: bool = True):
    """Return the ``col`` child of *parent*, creating it when absent."""
    col = G.get(parent, "col")
    if col is None:
        col = colinfo(name, logical)
        if insert_first:
            parent[2].insert(0, ("col", col))
        else:
            G.set_(parent, "col", col)
        return col
    _set_colinfo(col, name, logical)
    return col


def _set_colinfo(node, name: str, logical: str):
    """Patch an existing #8 ColInfo node in place."""
    dim, dtype, db_type = DTYPE[logical]
    G.set_(node, "name", G.S(name))
    G.set_(node, "dtype", G.BY(dtype))
    G.set_(node, "dim", G.B(dim))
    G.set_(node, "db_type", G.I(db_type))
    # 11.0 donors carry a display name (``view``); leaving the donor's value
    # would show e.g. 产线 for a column now called 维度.
    if G.get(node, "view") is not None:
        G.set_(node, "view", G.S(name))
    return node


def query_ref(name: str, folder: str = "__template__") -> dict:
    """AssetRef(16902) pointing at a query snapshot embedded in the page."""
    return G.ASSETREF(16902, "Dashboard/%s/%s" % (folder, name))


# --------------------------------------------------------------------------
# embedded query snapshot (the ``.eqry`` payload)
# --------------------------------------------------------------------------
def build_query_payload(name: str, columns, rows) -> bytes:
    """Serialise an EmbedQuery payload (grid + column metadata) as zlib bytes.

    ``columns`` is a list of ``{"name","label","type","dim"}`` dictionaries,
    ``rows`` a list of lists aligned with ``columns``.
    """
    entries = [("ver", G.S("10.2")), ("props", G.INFO(I_ASSET_PROPS, [("id", G.S(str(uuid.uuid4())))])),
               ("_T_", G.S("_HD_"))]

    bcols = []
    for col in columns:
        logical = col.get("type", "string")
        dim, dtype, db_type = DTYPE[logical]
        dim = bool(col.get("dim", dim))
        bcols.append(G.INFO(I_COLINFO, [
            ("db_type", G.I(db_type)),
            ("frags", G.BY(-1)),
            ("isAdvance", G.B(False)),
            ("name", G.S(col["name"])),
            ("dtype", G.BY(dtype)),
            ("dim", G.B(dim)),
        ]))

    entries.append(("bcols", G.ARR(bcols)))
    entries.append(("gridLen", G.I(len(rows) + 1)))
    entries.append(("srows", G.I(5000)))
    entries.append(("access", G.INFO(I_QRY_ACCESS, [("cols", G.ARR([]))])))
    entries.append(("meta", G.INFO(I_QRY_META, [("cols", G.ARR([])), ("dictionaries", G.ARR([]))])))
    for key in ("folders", "qfolders", "scols", "params", "hiers", "aggrCols"):
        entries.append((key, G.ARR([])))

    for idx, col in enumerate(columns):
        logical = col.get("type", "string")
        values = []
        for row in rows:
            values.append(_typed(row[idx], logical))
        entries.append(("G5_COL_" + col["name"], G.ARR(values)))

    return zlib.compress(G.write_data(entries), 6)


def _typed(value, logical: str):
    if value is None or value == "":
        return ("null",)
    if logical in ("number", "double"):
        return ("double", float(value))
    if logical in ("int",):
        return G.S(str(int(value)))
    if logical == "bool":
        if isinstance(value, str):
            return G.B(value.strip().lower() in ("1", "true", "y", "yes", "是"))
        return G.B(bool(value))
    return G.S(str(value))


def info_file(data: bytes, ts: int | None = None):
    """Wrap a payload into a g5.rep.info.InfoFile node."""
    return G.INFO(I_INFO_FILE, [
        ("data", G.BYTES(data)),
        ("changeTS", G.L(ts if ts is not None else now_ms())),
    ])


def _folder_children(leaves):
    """Build nested InfoFolder nodes from {'a/b/c': node} paths."""
    root = {}
    for path, node in leaves.items():
        parts = [p for p in path.split("/") if p]
        cursor = root
        for part in parts[:-1]:
            cursor = cursor.setdefault(part, {})
        cursor[parts[-1]] = node

    def wrap(tree):
        pairs = []
        for key, value in tree.items():
            if isinstance(value, dict):
                pairs.append((key, G.INFO(I_INFO_FOLDER, [("children", G.MAP_STD(wrap(value)))])))
            else:
                pairs.append((key, value))
        return pairs

    return wrap(root)


# --------------------------------------------------------------------------
# elements
# --------------------------------------------------------------------------
def _place(node, spec):
    model = G.get(node, "model")
    pos = spec.get("pos", [40, 40])
    size = spec.get("size", [400, 300])
    G.set_(model, "pos", G.PT(int(pos[0]), int(pos[1])))
    G.set_(model, "size", G.DIM(int(size[0]), int(size[1])))
    if spec.get("name"):
        G.set_(model, "name", G.S(spec["name"]))
    if G.get(model, "visible") is None:
        G.set_(model, "visible", G.B(True))
    return model


def _clear_donor_filters(model):
    """Drop a donor chart/table's own query filter (``?{类型}`` etc.).

    11.0 donors carry ``filter``/``filterMap0`` from the page they were taken
    from.  Leaving them in makes the new page filter/reference columns that do
    not exist (and can NPE in the open path).  A real filter-less table has no
    ``filter`` key and an empty ``filterMap0``.
    """
    if model is None or model[0] != "info":
        return
    G.remove(model, "filter")
    if G.get(model, "filterMap0") is not None:
        G.set_(model, "filterMap0", G.MAP_STD([]))


#: standard control sizes (user 2026-11-26)
FILTER_DEFAULT_SIZE = (240, 36)
BUTTON_DEFAULT_SIZE = (100, 36)
FILTER_KINDS = {"list", "combo", "textparam", "dateparam", "date", "filterlist", "tree", "barfilter"}
BUTTON_KINDS = {"commit", "barcommit"}


def _with_default_size(spec, size):
    """Return a shallow copy with ``size`` filled in when the spec omits it."""
    if spec.get("size"):
        return spec
    out = dict(spec)
    out["size"] = list(size)
    return out


def _anchor_model(models, names=None):
    """Last filter control model, in page/spec order."""
    if names is None:
        names = list(models)
    for name in reversed(names):
        model = models.get(name)
        if model is None:
            continue
        # the model class is the only reliable marker here; kind lives on spec
        if G.get(model, "pos") is not None and G.get(model, "size") is not None:
            return model
    return None


def _auto_button_spec(spec, anchor, page_width):
    """Place a button to the right of ``anchor``; wrap below when it overflows."""
    spec = _with_default_size(spec, BUTTON_DEFAULT_SIZE)
    if spec.get("pos") or anchor is None:
        return spec
    ax, ay = G.val(G.get(anchor, "pos")) or (20, 15)
    aw, ah = G.val(G.get(anchor, "size")) or FILTER_DEFAULT_SIZE
    bw, bh = spec["size"]
    gap = 16
    margin = 16
    x = ax + aw + gap
    if x + bw > page_width - margin:
        x = ax
        y = ay + ah + 8
    else:
        y = ay
    out = dict(spec)
    out["pos"] = [x, y]
    return out


#: element-filter operator codes (g5.db.filter.Condition.op)
FILTER_OPS = {
    "eq": 1, "in": 9, "gt": 2, "ge": 3, "lt": 4, "le": 5,
    "ne": 6, "like": 17, "contains": 17,
}


#: element-filter defaults for a ``date`` output column.
#: 10.2 uses a timestamp-style condition (12/12/93); the 11.0 builder
#: overrides this with the factory's date shape (13/13/91).
DATE_FILTER = (12, 12, 93, True)


def _filter_literal(value, logical, col):
    if logical == "string" and isinstance(value, str) and "?{" not in value:
        return G.S(value)
    if logical == "int" and type(value) is int and -(2**63) <= value < 2**63:
        return G.L(value)
    if logical in ("number", "double") and type(value) in (int, float) and abs(value) <= float_info.max:
        return ("double", float(value))
    raise ValueError(f"过滤列 {col!r}: 固定值 {value!r} 与列类型 {logical!r} 不匹配，或包含参数占位符")


def _filter_cond(item, column_types):
    col = item["col"]
    logical = column_types.get(col, "string")
    fixed = "value" in item
    if fixed and "param" in item:
        raise ValueError(f"过滤列 {col!r}: value 和 param 只能选一个")
    op = FILTER_OPS[item.get("op", "eq")]
    if fixed:
        value = item["value"]
        if op == FILTER_OPS["in"]:
            if not isinstance(value, list) or not value:
                raise ValueError(f"过滤列 {col!r}: in 的 value 需要非空数组")
            b = G.ARR([_filter_literal(v, logical, col) for v in value])
        else:
            b = _filter_literal(value, logical, col)
        dim, dtype, db_type = query.DTYPE[logical]
        defaults = (5 if logical == "number" else dtype, dtype, db_type, dim)
    elif logical == "number":
        defaults = (5, 10, 3, False)
    elif logical == "date":
        # 11.0 factory date filters use type/dtype 13 + db_type 91
        # (``Date``).  build11 overrides DATE_FILTER; 10.2 keeps 12/93.
        defaults = DATE_FILTER
    elif logical == "timestamp":
        defaults = (12, 12, 93, True)
    else:
        defaults = (2, 2, 12, True)
    typ = int(item.get("type", defaults[0]))
    dtype = int(item.get("dtype", defaults[1]))
    db_type = int(item.get("db_type", defaults[2]))
    dim = bool(item.get("dim", defaults[3]))
    a = G.INFO(8, [
        ("dtype", G.BY(dtype)), ("db_type", G.I(db_type)),
        ("name", G.S(col)), ("stype", G.BY(0)), ("frags", G.BY(-1)),
        ("dim", G.B(dim)), ("view", G.S(col)), ("showType", G.BY(0)),
        ("isAdvance", G.B(False)), ("dlvl", G.BY(0)),
    ])
    if not fixed:
        param = item.get("param")
        if not param:
            raise ValueError(f"过滤列 {col!r}: 过滤条件缺少 value 或 param")
        b = G.S("?{%s}" % param)
        if op == FILTER_OPS["in"]:
            b = G.ARR([b])
    return G.INFO(23, [
        ("op", G.BY(op)), ("type", G.BY(typ)), ("negated", G.B(False)),
        ("a", a), ("b", b), ("checkAll", G.B(False)),
    ])


def _filter_tree(items, column_types):
    """Build the AND tree for a list of simple filter specs."""
    conds = [_filter_cond(item, column_types) for item in items]
    tree = conds[-1]
    for cond in reversed(conds[:-1]):
        tree = G.INFO(20, [("left", cond), ("right", tree)])
    return tree


def _apply_element_filters(model, spec, column_types, qref):
    """Write simple editor filters onto a chart/table model.

    Each condition takes a literal ``value`` or a named ``param``. Both forms
    populate the element's ``filter`` tree and the bound query's ``filterMap0``
    entry without changing the SQL.
    """
    items = spec.get("filters") or []
    if not items or model is None or model[0] != "info":
        return
    tree = _filter_tree(items, column_types)
    G.set_(model, "filter", tree)
    G.set_(model, "filterMap0", ("map16", [
        ("_M^K_", G.ARR([deep(qref)])),
        ("_M^V_", G.ARR([tree])),
    ]))


#: which ``g5.chart.opt.*MarkOpt`` subclass each chart type expects.  The
#: renderer casts ``SingleMarkCol.mopt`` to the class implied by ``mtype`` and
#: throws ``ClassCastException`` when they disagree (e.g. template's
#: StackMarkOpt used for a LINE chart).
MOPT = {
    1: 537, 257: 537, 513: 537, 769: 537, 1537: 537, 1793: 537,   # bar family
    2: 538, 514: 538, 1538: 538,                                    # line
    8: 538, 520: 538, 1544: 538,                                    # area (drawn by line opt)
    528: 536, 784: 536,                                             # pie
    544: 539,                                                       # ring / donut
    540: 540,                                                       # point
    541: 540,                                                       # scatter (point opt)
}


_MOPT_CACHE = {}


def _mopt_donor(mtype: int, bihome: str = DEFAULT_BIHOME):
    """Clone a *populated* option object of the class `mtype` requires.

    An empty ``INFO(want, [])`` is not enough: the renderer dereferences fields
    like ``lineStyle``/``showPoints`` on a LineMarkOpt (NullPointerException at
    draw time), so borrow a real one from a template of the same chart type.
    """
    want = MOPT.get(mtype)
    if want is None:
        return None
    key = (want, bihome)
    if key in _MOPT_CACHE:
        return _MOPT_CACHE[key]
    found = None
    for pattern in {CHART_TEMPLATES.get(1), CHART_TEMPLATES.get(2), CHART_TEMPLATE}:
        if not pattern:
            continue
        try:
            node = load_element("chart", bihome, None)
        except Exception:
            continue
        break
    # try the type-specific template first, then the bar/line donors
    order = []
    if mtype in CHART_TEMPLATES:
        order.append(CHART_TEMPLATES[mtype])
    order += [CHART_TEMPLATE, CHART_TEMPLATES[1], CHART_TEMPLATES[2]]
    for pattern in order:
        path = _component_path(pattern, bihome)
        try:
            elems = G.map_dict(dict(G.decode_db(open(path, "rb").read())).get("elems")) or {}
        except Exception:
            continue
        for _name, element in elems.items():
            if element[0] != "info" or element[1] != 208:
                continue
            qinfos = G.get(G.get(element, "model"), "qinfos")
            if not qinfos or not qinfos[1]:
                continue
            for mark in (G.get(qinfos[1][0], "ycols") or ("arr", []))[1]:
                mopt = G.get(mark, "mopt")
                if isinstance(mopt, tuple) and mopt[0] == "info" and mopt[1] == want:
                    found = deep(mopt)
                    break
            if found is not None:
                break
        if found is not None:
            break
    _MOPT_CACHE[key] = found
    return found


def _fix_mopt(ycol, mtype, bihome=DEFAULT_BIHOME):
    want = MOPT.get(mtype)
    if want is None:
        return
    mopt = G.get(ycol, "mopt")
    if isinstance(mopt, tuple) and mopt[0] == "info" and mopt[1] == want:
        return
    donor = _mopt_donor(mtype, bihome)
    # ``_mopt_donor`` is cached: assigning it directly would make every measure
    # of every chart share one mutable option node, so the last chart's tooltip
    # (and total/format edits) would overwrite all the others.
    G.set_(ycol, "mopt", deep(donor) if donor is not None else G.INFO(want, []))


#: a demo page that carries both a TabElem (``tab1``) and a GroupContainerElem
#: (``group4``); used as the structural donor for tabbed pages.
TAB_DONOR = os.path.join("dashboard", "__Mobile_case_file__",
                         "__Sales_data_analysis__.db")
TAB_DONOR_TAB = "tab1"
TAB_DONOR_GROUP = "group4"
#: a real *combo* chart (bar + point + line in one qinfo).  Cloning it is far
#: safer than assembling marks ourselves: qinfo.mtype=4 carries extra state
#: (blend, sub-mark wiring) that a hand-built qinfo does not reproduce.
COMBO_DONOR_PAGE = os.path.join("dashboard",
                                "__typical_function_demonstration_file__", "__chart_file__.db")
COMBO_DONOR_ELEMENT = "Chart24"
#: a demo page carrying one of every filter widget; cloned per filter element
PARAM_DONOR_PAGE = os.path.join("dashboard",
                                "__typical_function_demonstration_file__", "__filter_data_file__.db")
PARAM_DONOR = {"list": "select1", "date": "dateFilter1", "commit": "submit1",
               "filterlist": "selectList1", "tree": "treeParam1",
               "combo": "droplist1", "textparam": "input1"}
#: ``g5.chart.aesthetic.DefColorGuide`` (a plain ARGB int32 on ``color``)
I_COLOR_GUIDE = 503
#: ``g5.db.chart.ColorInfo``
I_COLOR_INFO = 551


def load_page_element(page_path: str, name: str):
    """Deep-copy one element out of a shipped demo page."""
    entries = G.decode_db(open(page_path, "rb").read())
    elems = G.map_dict(dict(entries).get("elems")) or {}
    if name not in elems:
        raise KeyError("element %r not in %s" % (name, page_path))
    return deep(elems[name])


def argb(value) -> int:
    """``'#FFC000'``/``0xFFC000`` -> signed int32 the product stores."""
    if isinstance(value, str):
        text = value.strip().lstrip("#")
        value = int(text, 16)
        if len(text) <= 6:
            value |= 0xFF000000
    value &= 0xFFFFFFFF
    return value - (1 << 32) if value >= (1 << 31) else value


def _paint(ycol, mtype: int, color=None, bihome=DEFAULT_BIHOME):
    """Force the mark option class implied by ``mtype`` and (optionally) a colour."""
    _fix_mopt(ycol, mtype, bihome)
    if color is None:
        return
    argb_color = argb(color)
    info = G.get(ycol, "color")
    if not info or info[0] != "info":
        G.set_(ycol, "color", G.INFO(I_COLOR_INFO, [("color", G.INFO(I_COLOR_GUIDE, [("color", G.I(argb_color))]))]))
        return
    guide = G.get(info, "color")
    if guide is None or guide[0] != "info":
        G.set_(info, "color", G.INFO(I_COLOR_GUIDE, [("color", G.I(argb_color))]))
        return
    # The 11.0 designer stores the effective mark colour in
    # ``DefColorGuide.cpattern.color`` (and ``rtcolor``); the direct
    # ``DefColorGuide.color`` field is a second slot that the UI may leave
    # behind.  Keep both in sync so the rendered colour is unambiguous.
    if G.get(guide, "color") is not None:
        G.set_(guide, "color", G.I(argb_color))
    cpattern = G.get(guide, "cpattern")
    if cpattern is not None and cpattern[0] == "info":
        if G.get(cpattern, "color") is not None:
            G.set_(cpattern, "color", G.I(argb_color))
        if G.get(cpattern, "rtcolor") is not None:
            G.set_(cpattern, "rtcolor", G.I(argb_color))


def _tip_format(spec):
    """Tooltip template in the product's syntax: ``列名:{col['输出列名']}``."""
    xs = spec.get("x") or []
    lines = []
    if xs:
        lines.append("%s:{col['%s']}" % (xs[0], xs[0]))
    for measure in spec.get("y", []):
        if isinstance(measure, str):
            measure = {"col": measure}
        lines.append("%s:{col['%s']}" % (measure.get("label", measure["col"]), measure["col"]))
    return "\n".join(lines)


#: g5.meta.t.impl.* -> the aggregate prefix the server uses in a total alias
_TOTAL_PREFIX = {
    "sum": "Sum", "count": "Count", "dcount": "Count",
    "avg": "Avg", "max": "Max", "min": "Min", "none": "",
}


def _clean_measure_display(measure_col, measure_agg, y):
    """Rebind a cloned measure's display-only column references.

    Every measure template in ``bihome11`` comes from a real factory page, so
    it still carries that page's ``text.cols`` (data-label column) and
    ``topt.keys`` (total-label aggregates) — e.g. the vertical-bar donor's
    ``pass_rate``.  Those names are not necessarily output by the new query;
    the server adds them to the generated SQL around the query's ``SUB_QRY``
    and Doris then fails with ``Unknown column 'pass_rate' in 'table list'``.
    A factory measure normally has an empty ``text.cols`` and only its own
    column in ``topt.keys``, so rebuild both slots from *this* measure.
    """
    text = G.get(y, "text")
    if text is not None:
        # "282/338" of the factory measures carry no separate label column;
        # the mark's ``showValues`` still renders the measure.
        G.set_(text, "cols", G.ARR([]))

    topt = G.get(y, "topt")
    if topt is not None:
        prefix = _TOTAL_PREFIX.get(measure_agg or "sum", "Sum")
        key = (prefix + "_" + measure_col) if prefix else measure_col
        G.set_(topt, "keys", G.ARR([G.S(key)]))
        formats = G.get(topt, "formats")
        if formats is not None and formats[0] == "arr" and formats[1]:
            fmt = deep(formats[1][0])
            numfmt = G.get(fmt, "format")
            if numfmt is not None and numfmt[0] == "info":
                # the donor's pattern was built for its own rate column; a
                # generic number pattern covers counts and percentage values.
                G.set_(numfmt, "pattern", G.S("#,##0.###"))
                # richPattern embeds donor column metadata (colName/refNames)
                G.remove(numfmt, "richPattern")
            G.set_(topt, "formats", G.ARR([fmt]))
        else:
            G.set_(topt, "formats", G.ARR([]))

    # the mark donor (bar/line/pie template) also has total-label keys for its
    # own columns; the total row is display-only, so drop the stale bindings.
    mopt = G.get(y, "mopt")
    total = G.get(mopt, "totalOpt") if mopt is not None else None
    if total is not None and total[0] == "info":
        if G.get(total, "keys") is not None:
            G.set_(total, "keys", G.ARR([]))
        if G.get(total, "formats") is not None:
            G.set_(total, "formats", G.ARR([]))


def make_chart(spec, qref, column_types, bihome=DEFAULT_BIHOME):
    mtype = MTYPE[spec.get("chart", "bar")]
    node = load_element("chart", bihome, mtype)
    model = _place(node, spec)
    _clear_donor_filters(model)
    _apply_element_filters(model, spec, column_types, qref)
    cinfo = G.get(model, "cinfo")
    if spec.get("title"):
        set_chart_title(model, spec["title"], _chart_rttitle(spec))
    else:
        set_chart_title(model, "", None, visible=False)
    if spec.get("title") and G.get(model, "title") is not None:
        G.set_(model, "title", G.S(spec["title"]))

    if G.get(model, "script") is not None:
        # template scripts reference the original element name ("图表39.axisrange…")
        G.set_(model, "script", G.S(""))

    qinfos = G.get(model, "qinfos")
    qi = deep(qinfos[1][0])
    G.set_(qi, "mtype", G.SH(mtype))
    G.set_(qi, "src", deep(qref))

    # ---- binding slots -------------------------------------------------
    # Templates differ in *what class* they put in xcols/ycols (a pie may bind
    # a ChartDimCol in ycols, for example).  Always rebuild both slots from a
    # canonical donor so the shape matches what the renderer expects.
    xproto, yproto = _binding_protos(bihome)
    xcols = []
    for name in spec.get("x", []):
        col = deep(xproto)
        _ensure_colinfo(col, name, column_types.get(name, "string"))
        if G.get(col, "uname") is not None:
            G.set_(col, "uname", G.S(name))
        G.set_(col, "gspan", G.B(True))
        xcols.append(col)
    G.set_(qi, "xcols", G.ARR(xcols))

    # ---- measures (y axis) ---------------------------------------------
    ycols = []
    for measure in spec.get("y", []):
        if isinstance(measure, str):
            measure = {"col": measure}
        y = deep(yproto)
        G.set_(y, "mtype", G.SH(mtype))
        _fix_mopt(y, mtype, bihome)
        sub = G.get(y, "subcol")
        if sub is None:
            sub = G.INFO(I_MEASURE, [])
            y[2].insert(0, ("subcol", sub))
        _ensure_colinfo(sub, measure["col"], column_types.get(measure["col"], "number"))
        G.set_(sub, "uname", G.S(measure.get("label", measure["col"])))
        G.set_(sub, "total", G.INFO(AGG[measure.get("agg", "sum")], []))
        # every measure inherits the *same* DefColorGuide from the template, so a
        # multi-series chart paints all lines in one colour unless the spec names
        # one (y[].color).  Same helper the combo-chart path uses.
        _paint(y, mtype, measure.get("color"), bihome)
        _clean_measure_display(measure["col"], measure.get("agg", "sum"), y)
        # the cloned mark still carries the donor page's tooltip text
        # ("产品种类:{col['产品种类']}"); point it at *this* chart's columns.
        mopt = G.get(y, "mopt")
        if mopt is not None:
            tip = _tip_format(spec)
            for key in ("defTipFormat", "tipFmt"):
                if G.get(mopt, key) is not None:
                    G.set_(mopt, key, G.S(tip))
        ycols.append(y)
    # ---- legend ---------------------------------------------------------
    # The donor template omits LegendOpt.visible, which the product reads as
    # "hidden"; a multi-measure chart then shows coloured lines nobody can name.
    if cinfo is not None:
        legends_opt = G.get(cinfo, "legends")
        if legends_opt is not None:
            G.set_(legends_opt, "visible", G.B(True))
            # standard: do not paint a legend title/caption
            if G.get(legends_opt, "title") is not None:
                G.remove(legends_opt, "title")
        for pair in G.get(cinfo, "legend") or []:
            opt = G.get(pair, "opt")
            if opt is not None:
                G.set_(opt, "visible", G.B(True))
    if spec.get("series"):
        return make_combo_chart(spec, qref, column_types, bihome)

    if False:
        # combo chart: one qinfo, several marks, each with its *own* mtype.
        # ``qinfo.mtype`` becomes 4 ("组合图") like the product's own combo pages.
        marks = []
        kinds = set()
        for item in spec["series"]:
            kind = item.get("type", "bar")
            kinds.add(kind)
            mark_mtype = MTYPE.get(kind, MTYPE["bar"])
            node = deep(yproto)
            sub = G.get(node, "subcol") or G.INFO(I_MEASURE, [])
            if G.get(node, "subcol") is None:
                node[2].insert(0, ("subcol", sub))
            _ensure_colinfo(sub, item["col"], column_types.get(item["col"], "number"))
            G.set_(sub, "uname", G.S(item.get("label", item["col"])))
            G.set_(sub, "total", G.INFO(AGG[item.get("agg", "sum")], []))
            _paint(node, mark_mtype, item.get("color"), bihome)
            marks.append(node)
        G.set_(qi, "ycols", G.ARR(marks))
        G.set_(qi, "mtype", G.SH(4 if len(kinds) > 1 else MTYPE[list(kinds)[0]]))
        G.set_(qi, "blend", G.SH(spec.get("blend", 4)))
        G.set_(qi, "aggregate", G.B(True))
        G.set_(model, "qinfos", G.ARR([qi]))
        _rebind_assets(model, qref)
        return node

    series = spec.get("series")
    if series:
        # group/series dimension: the pie/bar renderer draws one chart per
        # value of this dimension and uses xcols as its slices.
        sdim = deep(xproto)
        _ensure_colinfo(sdim, series, column_types.get(series, "string"))
        G.set_(sdim, "gspan", G.B(True))
        G.set_(qi, "ycols", G.ARR([sdim] + ycols))
    else:
        G.set_(qi, "ycols", G.ARR(ycols))
    if mtype in (528, 784):
        # blend=2 means "one chart per series"; a pie wants a single chart.
        G.set_(qi, "blend", G.SH(1))
    G.set_(qi, "aggregate", G.B(True))
    G.set_(model, "qinfos", G.ARR([qi]))
    _rebind_assets(model, qref)
    # QDBModel.exclude ("exc") makes the server skip dependency discovery for
    # this element: QDBModel.getQueryDep bails out at `if (exclude) goto 338`,
    # so no "table -> filter" ElemDep is generated and a filter apply never
    # refreshes the table.  The shipped demo pages never carry this key.
    model = (model[0], model[1], [(k, v) for (k, v) in model[2] if k != "exc"])
    G.set_(node, "model", model)
    return node


def _chart_rttitle(spec):
    """The chart's runtime title: ``x/y`` column names (e.g. 铸造编号/超差量)."""
    if spec.get("rttitle"):
        return str(spec["rttitle"])
    labels = [str(v) for v in (spec.get("x") or [])]
    for measure in spec.get("y") or []:
        if isinstance(measure, dict):
            labels.append(str(measure.get("label") or measure.get("col")))
        else:
            labels.append(str(measure))
    return "/".join(v for v in labels if v)


def set_chart_title(model, text: str, rttitle=None, visible=True):
    """Write the chart caption and its runtime title.

    Factory charts carry the visible caption in ``cinfo.xtitle`` (``isX=True``
    but rendered as the chart title); a few pages also have a ``cinfo.ytitle``
    object.  ``rttitle`` is the runtime text (usually ``x/y`` names) and must
    not keep the donor page's columns.
    """
    cinfo = G.get(model, "cinfo")
    if cinfo is None:
        return
    for key in ("xtitle", "ytitle"):
        target = G.get(cinfo, key)
        if target is None:
            continue
        G.set_(target, "title", G.S(text))
        if G.get(target, "rttitle") is not None:
            G.set_(target, "rttitle", G.S(rttitle if rttitle is not None else text))
        if G.get(target, "visible") is not None:
            G.set_(target, "visible", G.B(bool(visible)))


_THIN_LINE_CACHE = {}


def _thin_line_mark(bihome: str = DEFAULT_BIHOME):
    """The plain line mark used by the standalone line chart (thin stroke, no
    per-point markers).  The combination-chart donor draws its lines as a chain
    of large beads, which is wrong for a 288-slot trend line."""
    key = bihome
    if key in _THIN_LINE_CACHE:
        return deep(_THIN_LINE_CACHE[key])
    node = load_element("chart", bihome, MTYPE["line"])
    qi = G.get(G.get(node, "model"), "qinfos")[1][0]
    mark = deep(G.get(qi, "ycols")[1][0])
    _THIN_LINE_CACHE[key] = mark
    return deep(mark)


def make_combo_chart(spec, qref, column_types, bihome=DEFAULT_BIHOME):
    """Combination chart (bars + line in one frame), cloned from a real combo."""
    node = load_page_element(os.path.join(bihome, COMBO_DONOR_PAGE), COMBO_DONOR_ELEMENT)
    model = _place(node, spec)
    _clear_donor_filters(model)
    _apply_element_filters(model, spec, column_types, qref)
    if G.get(model, "script") is not None:
        G.set_(model, "script", G.S(""))
    if spec.get("title"):
        set_chart_title(model, spec["title"], _chart_rttitle(spec))
    else:
        set_chart_title(model, "", None, visible=False)

    qi = G.get(G.get(model, "qinfos"), "x") if False else G.get(model, "qinfos")[1][0]
    G.set_(qi, "src", deep(qref))

    # NOTE: the donor's own x dimension is a *derived date* column
    # (``isAutoCreated``/``dlvl``/``view='__date__'``), and reusing it makes the
    # renderer emit ``year(`Time`)``-style grouping SQL.  Take a plain
    # ``ChartDimCol`` from the bar donor instead.
    plain_x, plain_y = _binding_protos(bihome)
    xcols = []
    for name in spec.get("x", []):
        col = deep(plain_x)
        _ensure_colinfo(col, name, column_types.get(name, "string"))
        G.set_(col, "gspan", G.B(True))
        xcols.append(col)
    G.set_(qi, "xcols", G.ARR(xcols))

    donor_y = (G.get(qi, "ycols") or ("arr", []))[1]
    by_type = {}
    for candidate in donor_y:
        by_type.setdefault(G.val(G.get(candidate, "mtype")), candidate)
    marks = []
    series_types = []
    for index, item in enumerate(spec.get("series", [])):
        # inside a combination chart the *point* mark is mtype 4 (the shipped
        # combo donor carries one), not the standalone scatter type 540.
        series_type = MTYPE.get(item.get("type", "bar"), MTYPE["bar"])
        if item.get("type") in ("point", "scatter"):
            series_type = 4
        if item.get("stack") and series_type in (1, 257):
            series_type = 513 if series_type == 1 else 769
        series_types.append(series_type)
        # pick a donor mark of the *same* mtype: indexing by position gives a
        # point mark to a bar series and the chart draws triangles instead.
        if series_type in (2, 514):
            # plain thin line mark instead of the donor's beaded line
            mark = _thin_line_mark(bihome)
        elif series_type in (1, 257) and not item.get("stack"):
            # plain grouped bar mark (the combo donor's bar is a *stacked* mark;
            # cloning it would turn grouped bars into a stack)
            mark = deep(plain_y)
        else:
            donor = by_type.get(series_type) or by_type.get(MTYPE["bar"]) or donor_y[0]
            mark = deep(donor)
        # the mark's own mtype/rtmtype decide how the renderer paints it; keep
        # them in step with the requested series type
        G.set_(mark, "mtype", G.SH(series_type))
        G.set_(mark, "rtmtype", G.SH(series_type))
        sub = G.get(mark, "subcol")
        if sub is None:
            sub = G.INFO(I_MEASURE, [])
            mark[2].insert(0, ("subcol", sub))
        _ensure_colinfo(sub, item["col"], column_types.get(item["col"], "number"))
        G.set_(sub, "uname", G.S(item.get("label", item["col"])))
        G.set_(sub, "total", G.INFO(AGG[item.get("agg", "sum")], []))
        # aopt (axis options) lives on the mark's *sub-column*.  A mark that
        # came without ``visible`` (point/line donors) hides the whole y axis,
        # so force it on.
        aopt = G.get(sub, "aopt") or G.get(mark, "aopt")
        if aopt is not None:
            if G.get(aopt, "visible") is None:
                aopt[2].insert(0, ("visible", G.B(True)))
            else:
                G.set_(aopt, "visible", G.B(True))
            # -1 = primary (left) axis, -2 = secondary (right) axis.  Factory
            # dual-axis combo pages use exactly this pair on the mark's aopt.
            axis = str(item.get("axis", item.get("yaxis", "primary"))).lower()
            ptype = -2 if axis in ("secondary", "right", "y2", "2", "1") else -1
            if G.get(aopt, "ptype") is None:
                aopt[2].insert(0, ("ptype", G.BY(ptype)))
            else:
                G.set_(aopt, "ptype", G.BY(ptype))
        # totals belong to stacked bars in the donor; a report combo should not
        # paint a running total row above the categories
        topt = G.get(mark, "topt")
        if topt is not None and G.get(topt, "visible") is not None:
            G.set_(topt, "visible", G.B(False))
        _clean_measure_display(item["col"], item.get("agg", "sum"), mark)
        if spec.get("no_zero"):
            sopt = G.get(aopt, "sopt")
            if sopt is not None and G.get(sopt, "autoAxisContainZero") is not None:
                G.set_(sopt, "autoAxisContainZero", G.B(False))
        # the combo donor's line marks carry a marker ``size`` block: a 288-slot
        # line then renders as a chain of beads.  Lines want plain strokes.
        if series_type in (2, 514) and not item.get("markers"):
            for key in ("size", "size2"):
                blk = G.get(mark, key)
                inner = G.get(blk, "size") if blk is not None else None
                if inner is not None:
                    for f in ("largest", "size", "smallest"):
                        if G.get(inner, f) is not None:
                            G.set_(inner, f, G.BY(0))
        if series_type == 4 and item.get("point_size"):
            mopt = G.get(mark, "mopt")
            if mopt is not None and G.get(mopt, "size") is not None:
                G.set_(mopt, "size", G.BY(int(item["point_size"])))
        _paint(mark, series_type, item.get("color"), bihome)
        mopt = G.get(mark, "mopt")
        if mopt is not None and series_type in (1, 257, 513, 769, 1537, 1793):
            # bars in one qinfo only stack when every mark opts in; grouped
            # bars (the default here) must explicitly say no.
            for key, value in (("stackValues", bool(item.get("stack", False))),
                               ("showValues", bool(item.get("show_values", False)))):
                if G.get(mopt, key) is None:
                    mopt[2].append((key, G.B(value)))
                else:
                    G.set_(mopt, key, G.B(value))
        elif mopt is not None and G.get(mopt, "showValues") is not None:
            G.set_(mopt, "showValues", G.B(bool(item.get("show_values", False))))
        marks.append(mark)
    G.set_(qi, "ycols", G.ARR(marks))
    # factory bar+line combos declare qinfo.mtype=2 (line); bar-only pages use 1
    if 2 in series_types or 514 in series_types:
        G.set_(qi, "mtype", G.SH(2))
    elif 4 in series_types:
        G.set_(qi, "mtype", G.SH(4))
    elif 1 in series_types:
        G.set_(qi, "mtype", G.SH(1))
    G.set_(qi, "aggregate", G.B(True))
    G.set_(model, "qinfos", G.ARR([qi]))
    _rebind_assets(model, qref)
    # QDBModel.exclude ("exc") makes the server skip dependency discovery for
    # this element: QDBModel.getQueryDep bails out at `if (exclude) goto 338`,
    # so no "table -> filter" ElemDep is generated and a filter apply never
    # refreshes the table.  The shipped demo pages never carry this key.
    model = (model[0], model[1], [(k, v) for (k, v) in model[2] if k != "exc"])
    G.set_(node, "model", model)
    return node


#: 11.0 detail tables default to the page bar; 10.2 keeps the old scrolling
#: table default.  ``build11`` overrides this to True.
TABLE_PAGED_DEFAULT = False


def make_table(spec, qref, column_types, bihome=DEFAULT_BIHOME):
    node = load_element("table", bihome)
    model = _place(node, spec)
    _clear_donor_filters(model)
    _apply_element_filters(model, spec, column_types, qref)
    if spec.get("title") and G.get(model, "title") is not None:
        G.set_(model, "title", G.S(spec["title"]))

    # the template shows its own component name as a header; a report table
    # should not, so hide it unless the spec asks for a title.
    if G.get(model, "showTitle") is not None:
        G.set_(model, "showTitle", G.B(bool(spec.get("title"))))
    # 11.0 factory detail tables use the page bar by default (84/95 tables
    # are ``paged=true``).  A spec can opt into a single scrolling table with
    # ``"paged": false``; ``pageScrollType=0`` + ``fitWidth=false`` still
    # keeps the horizontal scroll.
    for key, value in (("paged", bool(spec.get("paged", TABLE_PAGED_DEFAULT))),
                       ("rowsPerPage", spec.get("rows_per_page", 100)),
                       ("colAutoWidth", spec.get("col_width", 100)), ("fitWidth", False),
                       ("pageScrollType", 0), ("isPageScroll", True)):
        if G.get(model, key) is not None:
            G.set_(model, key, G.B(value) if isinstance(value, bool) else G.I(value))
    if spec.get("line_num") is False and G.get(model, "lineNum") is not None:
        G.set_(model, "lineNum", G.B(False))

    qinfos = G.get(model, "qinfos")
    qi = deep(qinfos[1][0])
    G.set_(qi, "src", deep(qref))
    G.set_(qi, "aggregate", G.B(True))
    # ``rtqinfo`` is the table's second DBQInfo; the factory keeps its
    # ``aggregate`` flag in sync with ``qinfos[0].aggregate``.
    rtq = G.get(model, "rtqinfo")
    if rtq is not None and rtq[0] == "info" and G.get(rtq, "aggregate") is not None:
        G.set_(rtq, "aggregate", G.B(True))

    # 11.0 standard: every table cell/header/title text is centred.
    # ``alignAndWrap=5`` is the dominant factory value (593/8906) and the
    # value used by the user-optimised TopN jar.
    fmts = G.get(model, "fmts")
    fmt_arr = (G.get(fmts, "dFormatArray") or ("arr", []))[1] if fmts else []
    for fmt in fmt_arr:
        if G.get(fmt, "alignAndWrap") is not None:
            G.set_(fmt, "alignAndWrap", G.BY(5))

    cols = G.get(qi, "cols")
    proto = deep(cols[1][0]) if cols and cols[1] else None
    new_cols = []
    for name in bindings.table_columns(spec, column_types):
        if proto is None:
            raise ValueError("table template without columns")
        col = deep(proto)
        _set_colinfo(G.get(col, "col"), name, column_types.get(name, "string"))
        new_cols.append(col)
    G.set_(qi, "cols", G.ARR(new_cols))
    G.set_(model, "qinfos", G.ARR([qi]))
    _rebind_assets(model, qref)
    # QDBModel.exclude ("exc") makes the server skip dependency discovery for
    # this element: QDBModel.getQueryDep bails out at `if (exclude) goto 338`,
    # so no "table -> filter" ElemDep is generated and a filter apply never
    # refreshes the table.  The shipped demo pages never carry this key.
    model = (model[0], model[1], [(k, v) for (k, v) in model[2] if k != "exc"])
    G.set_(node, "model", model)
    # ``rtqinfo`` is a ``QInfo`` wrapper (not a bare AssetRef): keep its shape
    # and only re-point the nested ``src`` at the same asset as ``qinfos[0]``.
    # Replacing it with a bare AssetRef makes the server reject the page with
    # ``AssetRef cannot be cast to QInfo``.
    rt = _find_child(model, "rtqinfo")
    if rt is not None:
        # ``rtqinfo`` is the QInfo the first execution / 319 refresh uses.  Its
        # ``src`` and its ``cols`` must both match the binding in ``qinfos[0]``:
        # a stale column list makes the server skip the element at page open.
        G.set_(rt, "src", deep(G.get(qi, "src")))
        cols = G.get(qi, "cols")
        if cols is not None:
            G.set_(rt, "cols", deep(cols))
    return node


def _find_child(node, key):
    for (k, v) in node[2]:
        if k == key:
            return v
    return None


def _place_filter(node, spec):
    model = _place(node, spec)
    layout = G.get(model, "layout")
    if layout is not None:
        px, py = G.val(G.get(model, "pos")) or (0, 0)
        w, h = G.val(G.get(model, "size")) or (200, 30)
        G.set_(layout, "pos", G.PT(px, py))
        G.set_(layout, "size", G.DIM(w, h))
    return model


def _rename_cols(node, name, dtype="string"):
    """Point every ``#8`` ColInfo inside ``node`` at ``name``."""
    if node is None or not isinstance(node, tuple):
        return
    if node[0] == "info":
        if node[1] == I_COLINFO:
            _set_colinfo(node, name, dtype)
            return
        for _key, child in node[2]:
            _rename_cols(child, name, dtype)
    elif node[0] == "arr":
        for child in node[1]:
            _rename_cols(child, name, dtype)
    elif node[0] in ("map16", "map22"):
        for _key, child in node[1]:
            _rename_cols(child, name, dtype)


I_PARAM_INFO = 52   # g5.db.ParamInfo


def INFO_PARAM_INFO(name, col=None, values=None, multi=False, dtype=2):
    """Page-level parameter declaration (``Dashboard.params``).

    ``values`` seeds the parameter so the page can run once on open (the
    product otherwise waits for the user to submit).  This is the same field
    the UI's 「默认值」 checkbox writes.

    ``dtype`` is the *value* type the product writes for the same widget:
    ``2`` for text/list parameters and ``12`` for a date parameter (verified
    against the shipped 「不同控件示例」 page: its ``input1`` date parameter is
    declared with ``dtype=12``).
    """
    entries = [("isAdvance", G.B(False)), ("editable", G.B(True))]
    if values:
        entries.append(("values", G.ARR([G.S(v) for v in values])))
    entries += [("name", G.S(name)), ("direct", G.BY(1)), ("dtype", G.BY(dtype)),
                ("strategy", G.B(True))]
    if multi:
        entries.append(("multi", G.B(True)))
    entries.append(("defaultType", G.BY(0)))
    return G.INFO(I_PARAM_INFO, entries)


def make_filter(spec, qref, column_types, bihome=DEFAULT_BIHOME):
    """A date/filter widget (``date``/``filterlist``) bound to one column of ``qref``.

    The product derives the option list (or the date range) from the bound
    query, so the only wiring needed is ``pqinfo``/``fqinfo`` → the query ref
    and the column name.
    """
    spec = _with_default_size(spec, FILTER_DEFAULT_SIZE)
    kind = spec.get("filter") or spec.get("kind") or "list"
    node = load_page_element(os.path.join(bihome, PARAM_DONOR_PAGE), PARAM_DONOR[kind])
    model = _place_filter(node, spec)
    G.set_(model, "name", G.S(spec["name"]))
    if spec.get("label"):
        G.set_(model, "title", G.S(spec["label"]))
    if G.get(model, "showTitle") is not None and spec.get("show_title", True):
        G.set_(model, "showTitle", G.B(True))
    holder_key = "pqinfo" if kind == "list" else "fqinfo"
    holder = G.get(model, holder_key)
    if holder is None:
        raise ValueError("%s model has no %s" % (kind, holder_key))
    G.set_(holder, "src", deep(qref))
    # every ColInfo inside the filter info names a source column; the donors
    # carry their own (Province/Time/...), so rewrite them all.
    _rename_cols(holder, spec["col"], column_types.get(spec["col"], "string"))
    model = G.get(node, "model")
    attrs = G.get(model, "attrs") if model is not None else None
    if attrs is not None and kind == "filterlist":
        G.set_(attrs, "submit", G.B(True))
    _rebind_assets(model, qref)
    return node


def param_value(spec):
    """Concrete value for a parameter control.

    ``"today"``/``"curdate"`` are resolved **at build time** to ``YYYY-MM-DD``:
    the product never leaves a declared parameter unset (an empty value makes
    DefGQuery short-circuit to an empty grid without touching the database),
    so a "default = today" page has to seed the date explicitly.
    """
    v = spec.get("value")
    if v is None:
        v = spec.get("default")
    if isinstance(v, str) and v.strip().lower() in ("today", "curdate"):
        return datetime.date.today().isoformat()
    return v


def _only_placeholder_options(select_list):
    """True when a donor combo's candidate list is empty or just the 「空」 placeholder."""
    if select_list is None:
        return True
    vals = G.get(select_list, "vals")
    items = vals[1] if vals is not None and vals[0] == "arr" else []
    if not items:
        return True
    for item in items:
        label = G.val(G.get(item, "lb"))
        value = G.val(G.get(item, "val"))
        if label not in (None, "空") and value not in (None, "空"):
            return False
    return True


def _resolve_textparam_dtype(spec, column_types):
    """TextParamModel 的控件类型：2 文本 / 12 时间戳 / 13 日期选择器 / 14 时间。

    日期型列（column type == date）默认必须是 **13 日期选择器**，
    不能退化成 12（时间戳输入框）/2（纯文本框）。显式 ``finput:0``（纯文本）
    与日期选择器冲突时直接报错，避免「本该点日历、结果要手输」。
    """
    explicit = spec.get("elem_dtype")
    if explicit is not None:
        ed = int(explicit)
    elif spec.get("finput") is not None and int(spec["finput"]) == 0:
        ed = 2
    else:
        col = spec.get("col")
        ctype = str((column_types or {}).get(col, spec.get("col_type") or "")).lower()
        if ctype == "date":
            ed = 13
        elif ctype in ("timestamp", "datetime"):
            ed = 12
        elif ctype == "time":
            ed = 14
        else:
            ed = 12
    if ed == 13 and spec.get("finput") is not None and int(spec["finput"]) == 0:
        raise ValueError(
            "%s: 日期控件不能用 finput:0（那是纯文本框）。去掉 finput，"
            "用 elem_dtype:13 日期选择器" % spec.get("name"))
    return ed


def make_param(spec, kind, qref, column_types):
    """A *parameter* control（列表参数 / 下拉参数 / 日期参数）。

    Cloned from the shipped 「不同控件示例」 page so the widget keeps the
    product's **default style** (no colour/font overrides) — restyling later
    can then be done once in the theme.  Only the bound column and the seeded
    values are rewritten.
    """
    spec = _with_default_size(spec, FILTER_DEFAULT_SIZE)
    if kind == "combo" and spec.get("multi"):
        raise ValueError("%s: combo 是单选下拉参数；多选请用 kind:'list'" % spec.get("name"))

    tpl = {"list": "param_list.bin", "combo": "param_combo.bin",
           "date": "param_date.bin", "textparam": "param_date.bin"}[kind]
    node = G.parse(open(os.path.join(TPL_DIR, tpl), "rb").read())
    model = G.get(node, "model")
    # 11.0 param donors (notably ``param_combo.bin``) still carry the donor
    # page's ``filter`` (``?{车间}``).  Left in, the new page filters on a
    # column that does not exist.  A real parameter control only publishes its
    # value through the bound page parameter, so drop the donor filter.
    _clear_donor_filters(model)
    # Cascading filters: a param control may filter its own candidate query by
    # upstream controls (机型 filtered by 工序, 模具 by 工序+机型).  Factory
    # ListParam models store this in ``model.filter`` only (no filterMap0).
    if spec.get("filters"):
        G.set_(model, "filter", _filter_tree(spec["filters"], column_types))
    G.set_(model, "name", G.S(spec["name"]))
    if G.get(model, "title") is not None and spec.get("label"):
        G.set_(model, "title", G.S(spec["label"]))
    if kind == "list" and spec.get("label"):
        # the 11.0 list donor has no title field at all; add it so the control
        # paints the same label as the combo/filter donors.
        G.set_(model, "title", G.S(str(spec["label"])))

    _place_filter(node, spec)
    if kind == "textparam":
        # a TextParamModel has no pqinfo: its value lives in ``model.val``.
        # Leave it empty unless the spec seeds one, so an "optional block"
        # query parameter stays unset (and the <PARAM>…</PARAM> block is
        # dropped) until the user actually picks a date.
        G.set_(model, "val", G.S(str(param_value(spec) or "")))
        # ``dtype``/``fInput.type``: 12 = timestamp, 13 = date-only widget.
        # 日期列（column type == date）自动用 13 日期选择器（见 _resolve_textparam_dtype）。
        ed = _resolve_textparam_dtype(spec, column_types)
        G.set_(model, "dtype", G.BY(ed))
        fi = G.get(model, "fInput")
        if fi is not None:
            G.set_(fi, "type", G.BY(ed))
        # ``finput: 0`` turns the same TextParamModel into a plain text box: the
        # date picker of this widget never writes the picked day back into the
        # page parameter, a text box does commit on Enter/blur.
        # In 11.0 the *model.dtype* is what selects the date/time widget; just
        # changing fInput.type leaves dtype=12 and the renderer still paints a
        # calendar.  A real plain-text param has dtype=2 and no fInput/def1.
        if spec.get("finput") is not None:
            fv = int(spec["finput"])
            if fv == 0:
                G.set_(model, "dtype", G.BY(2))
                G.remove(model, "fInput")
                G.remove(model, "def1")
                G.remove(model, "dateLevel")
            elif fi is not None:
                G.set_(fi, "type", G.BY(fv))
        # ``def1`` is a *relative* default (val=3/pre=N/lvl=5 -> "today - N
        # days"): the widget shows that date instead of ``model.val``, so the
        # offset has to be rewritten to 0 for a "default = today" picker.
        # Leaving ``def1`` out altogether makes the server skip the data query.
        dv = G.get(model, "def1")
        if dv is not None:
            G.set_(dv, "pre", G.BY(int(spec.get("relative_pre", 0))))
            G.set_(dv, "lvl", G.BY(5))
    holder = G.get(model, "pqinfo")
    if holder is not None:
        G.set_(holder, "src", deep(qref))
        _rename_cols(holder, spec["col"], column_types.get(spec["col"], "string"))
        if kind == "list" and G.get(holder, "label") is None:
            # ListParamModel.pqinfo carries both ``value`` (stored) and
            # ``label`` (displayed); the 11.0 donor only has ``value``.
            value_col = G.get(holder, "value")
            if value_col is not None:
                G.set_(holder, "label", deep(value_col))
        for ref_key in ("value", "label"):
            gcol = G.get(holder, ref_key)
            gcol = G.get(gcol, "col") if gcol is not None else None
            if gcol is not None:
                # Keep the display name on the bound column.  Clearing
                # ``view`` (the old donor-cleanup) made the list/combo show
                # blank candidates in the 11.0 designer.
                if G.get(gcol, "view") is not None:
                    G.set_(gcol, "view", G.S(spec["col"]))
                if G.get(gcol, "dlvl") is not None:
                    G.set_(gcol, "dlvl", G.SH(0))
        attrs = G.get(model, "attrs")
        if kind == "list":
            # 11.0 ``ListParamElem`` (下拉列表参数) is the *multi-select*
            # parameter control.  The switches live in ``attrs`` (the same
            # ``ListAttrs`` #133 shape as FilterListElem):
            #   single=False      -> allow more than one value
            #   isShowSelectAll   -> show the 全选 entry
            #   isSelectAll       -> current "all selected" state; leave off
            #                        unless the spec asks for it, otherwise the
            #                        optional SQL block may never be dropped.
            if attrs is None:
                attrs = G.INFO(133, [])
                G.set_(model, "attrs", attrs)
            G.set_(attrs, "single", G.B(bool(spec.get("single", False))))
            G.set_(attrs, "isShowSelectAll", G.B(bool(spec.get("show_select_all", True))))
            G.set_(attrs, "isSelectAll", G.B(bool(spec.get("select_all", False))))
            G.set_(attrs, "submit", G.B(True))
        vals = spec.get("values")
        # ``keep_options``: seed the page parameter default without replacing the
        # drop-down's candidate list, so the options still come from ``pqinfo``
        # (the bound query column).  The query must order the default first and
        # the control uses ``default_first`` to select it.
        if vals is None and spec.get("value") is not None and not spec.get("keep_options"):
            vals = [spec["value"]]
        if kind == "list" and vals is None:
            # The 11.0 list donor ships with the three demo lines selected.
            # Without an explicit ``values`` seed the list must start empty so
            # the query parameter is unset and the optional SQL block is
            # dropped (= all data), instead of filtering on demo values.
            sl = G.get(model, "selectList")
            if sl is not None:
                G.set_(sl, "vals", G.ARR([]))
                G.set_(sl, "dtype", G.I(0))
                G.set_(sl, "lbdtype", G.I(0))
            # ``totalRows`` is the candidate count, not the selected count
            # (factory ListParam: 4/5 candidates with 1 selected).  We cannot
            # know it without running the dictionary query, so keep the donor
            # value instead of writing 0 (0 is also the value the product's
            # STORE-hint importer tends to drop).
        if kind == "combo" and vals is None:
            # 11.0 ``param_combo.bin`` ships ``selectList=[{lb:'空'}]`` and
            # ``allowNull=true``.  Left alone, the dropdown offers 「空」 as a
            # real option and the first candidate is not selected.  A live
            # factory combo is normally ``selectList=[] + allowNull=false +
            # defValAttrs.defalutSel=true`` (candidates come from pqinfo).
            sl = G.get(model, "selectList")
            if _only_placeholder_options(sl):
                if sl is not None:
                    G.set_(sl, "vals", G.ARR([]))
                    G.set_(sl, "dtype", G.I(0))
                    G.set_(sl, "lbdtype", G.I(0))
                if G.get(model, "allowNull") is not None:
                    G.set_(model, "allowNull", G.B(bool(spec.get("allow_null", False))))
                if G.get(model, "ignoreNull") is not None:
                    G.set_(model, "ignoreNull", G.B(True))
                dv = G.get(model, "defValAttrs")
                if dv is not None:
                    default = spec.get("default_first")
                    if default is None:
                        default = True
                    G.set_(dv, "defalutSel", G.B(bool(default)))
        if vals is not None:
            sl = G.get(model, "selectList")
            if sl is not None:
                proto = None
                vals_node = G.get(sl, "vals")
                if vals_node is not None and vals_node[0] == "arr":
                    for item in vals_node[1]:
                        # 11.0 combo donor carries a placeholder ("空") without
                        # ``val``; cloning it would render the wrong label.
                        if G.get(item, "val") is not None:
                            proto = item
                        break
                items = []
                for v in vals:
                    if proto is not None and isinstance(proto, tuple) and proto[0] == "info":
                        item = deep(proto)
                        # 11.0 combo options carry ``lb`` (label); the 10.2
                        # shape carried ``val``.  Rewrite whichever exists.
                        if G.get(item, "lb") is not None:
                            G.set_(item, "lb", G.S(str(v)))
                        elif G.get(item, "val") is not None:
                            G.set_(item, "val", G.S(str(v)))
                        else:
                            item[2].append(("lb", G.S(str(v))))
                    else:
                        item = G.INFO(92, [("lb", G.S(str(v))), ("type", G.I(1))])
                    items.append(item)
                G.set_(sl, "vals", G.ARR(items))
                G.set_(sl, "dtype", G.I(0)); G.set_(sl, "lbdtype", G.I(0))
                if G.get(model, "totalRows") is not None:
                    G.set_(model, "totalRows", G.I(len(vals)))
        dv = G.get(model, "defValAttrs") or (G.get(attrs, "defValAttrs") if attrs is not None else None)
        if dv is not None:
            if kind == "list":
                # A list parameter with no seeded values must stay unselected:
                # selecting the first option would silently filter the page.
                default = spec.get("default_first")
                if default is None:
                    default = vals is not None
                G.set_(dv, "defalutSel", G.B(bool(default)))
            elif vals is not None or spec.get("default_first") is not None \
                    or spec.get("keep_options"):
                G.set_(dv, "defalutSel", G.B(bool(spec.get("default_first", True))))
        if attrs is not None and G.get(attrs, "submit") is not None:
            G.set_(attrs, "submit", G.B(True))
    _rebind_assets(model, qref)
    return node


def make_commit(spec, params, bihome=DEFAULT_BIHOME, targets=None):
    """A 查询/提交 button that refreshes every parameter listed in ``params``.

    ``commit_type`` follows the product's CommitElem semantics: 2 = 查询/刷新
    (parameter UIDs listed in ``selectedOptions``), 5 = 导出 (``selectedOptions``
    maps the target table/model UUID to its element name).
    """
    ctype = int(spec.get("commit_type", 2) or 2)
    node = load_page_element(os.path.join(bihome, PARAM_DONOR_PAGE), PARAM_DONOR["commit"])
    model = _place_filter(node, spec)
    G.set_(model, "name", G.S(spec["name"]))
    G.set_(model, "data", G.S(spec.get("label", "查询")))
    infos = G.get(model, "commitModels")
    proto = deep(infos[1][0]) if infos and infos[1] else None
    if proto is None:
        raise ValueError("commit template without commitModels")
    info = deep(proto)
    G.set_(info, "name", G.S(spec.get("label", "查询")))
    if ctype == 5:
        # export buttons map "<target model uuid>" -> "<element name>"
        selected = [(uid, G.S(name)) for uid, name in (targets or [])]
    else:
        selected = [(name, G.S(uid)) for name, uid in params]
    G.set_(info, "selectedOptions", G.MAP_STD(selected))
    G.set_(info, "commitType", G.I(ctype))
    G.set_(model, "commitModel", G.INFO(1575, [("commitType", G.I(ctype)), ("name", G.S(""))]))
    G.set_(model, "commitModels", G.ARR([info]))
    if G.get(model, "active") is not None:
        G.set_(model, "active", G.B(True))
    return node


def make_text(spec, bihome=DEFAULT_BIHOME):
    node = load_element("text", bihome)
    model = _place(node, spec)
    G.set_(model, "data", G.S(spec.get("text", "")))
    return node


QUERY_TYPES = (16897, 16902)


def _rebind_assets(node, qref):
    """Point every query reference inside an element at the page's query.

    ``qref`` is either an embedded snapshot (16902, path ``Dashboard/...``) or a
    live server-side query (16897, path ``<folder>/<name>``).
    """
    if not node:
        return
    if node[0] == "assetref":
        if node[1].get("type") in QUERY_TYPES:
            node[1]["type"] = qref[1]["type"]
            node[1]["path"] = qref[1]["path"]
            if qref[1].get("assetId"):
                node[1]["assetId"] = qref[1]["assetId"]
            else:
                node[1].pop("assetId", None)
        return
    if node[0] == "info":
        for _key, value in node[2]:
            _rebind_assets(value, qref)
    elif node[0] == "arr":
        for item in node[1]:
            _rebind_assets(item, qref)
    elif node[0] in ("map16", "map22"):
        for _key, value in node[1]:
            _rebind_assets(value, qref)


def make_element(spec, qref, column_types, bihome=DEFAULT_BIHOME):
    kind = spec.get("kind", "chart")
    if kind == "chart":
        return make_chart(spec, qref, column_types, bihome)
    if kind == "table":
        return make_table(spec, qref, column_types, bihome)
    if kind == "text":
        return make_text(spec, bihome)
    if kind == "list":
        return make_param(spec, "list", qref, column_types)
    if kind == "date":
        return make_filter(spec, qref, column_types, bihome)
    if kind == "filterlist":
        return make_filter(dict(spec, filter="filterlist"), qref, column_types, bihome)
    if kind == "combo":
        return make_param(spec, "combo", qref, column_types)
    if kind == "dateparam":
        # 显式日期选择器：elem_dtype 缺省 13；拒绝 finput:0 的纯文本框写法
        if "finput" in spec and int(spec["finput"]) == 0:
            raise ValueError("%s: dateparam 是日期选择器，不能写 finput:0" % spec.get("name"))
        spec = dict(spec)
        spec.setdefault("elem_dtype", 13)
        return make_param(spec, "textparam", qref, column_types)
    if kind == "textparam":
        return make_param(spec, "textparam", qref, column_types)
    if kind == "barfilter":
        return filterbar.make_filter(spec.get("filter", "filterlist"), spec, qref)
    if kind == "barcommit":
        return filterbar.make_commit(spec)
    raise ValueError("unknown element kind: %r" % (kind,))


# --------------------------------------------------------------------------
# page / meta / jar
# --------------------------------------------------------------------------
def _bbox(names, elems_models):
    xs, ys, xe, ye = [], [], [], []
    for name in names:
        model = elems_models[name]
        px, py = G.val(G.get(model, "pos")) or (0, 0)
        w, h = G.val(G.get(model, "size")) or (200, 100)
        xs.append(px); ys.append(py); xe.append(px + w); ye.append(py + h)
    return (min(xs), min(ys), max(xe) - min(xs), max(ye) - min(ys))


def build_page(spec, query_name: str, column_types, bihome=DEFAULT_BIHOME, live=None):
    base = G.parse(open(os.path.join(TPL_DIR, "page_base.bin"), "rb").read())

    name = spec["name"]
    width, height = spec.get("size", [1000, 700])
    user = spec.get("user", "admin")
    ts = now_ms()

    props = G.get(base, "props")
    G.set_(props, "creator", G.S(user))
    G.set_(props, "modifier", G.S(user))
    G.set_(props, "createTS", G.L(ts))
    G.set_(props, "modifyTS", G.L(ts))
    G.set_(props, "id", G.S(str(uuid.uuid4())))

    # 项目默认主题来自仓库根 theme.json（local 节）；spec.theme 显式写着时以 spec 为准。
    _theme = spec.get("theme")
    if _theme in (None, "", "auto", "default", "project"):
        theming.apply_local_theme(base)
    else:
        G.set_(base, "themeId", G.S(_theme))
    G.set_(base, "usize", G.DIM(width, -1))
    G.set_(base, "deviceType", G.S("pc"))
    G.set_(base, "layoutType", G.BY(1))

    filter_bar = bool(spec.get("filter_bar"))
    multi = isinstance(live, list)
    qref = live if multi else (live if live else query_ref(query_name))
    elems = []
    leaves = {}
    models = {}
    params = []
    param_infos = []
    filter_names = []
    depth = 200
    for item in spec.get("elements", []):
        index = item.get("query", 0) if multi else 0
        qref_i = qref[index] if multi else qref
        ct_i = column_types[index] if isinstance(column_types, list) else column_types
        if item.get("kind") in BUTTON_KINDS and not item.get("pos"):
            item = _auto_button_spec(item, _anchor_model(models, filter_names), width)
        elif item.get("kind") in BUTTON_KINDS:
            item = _with_default_size(item, BUTTON_DEFAULT_SIZE)
        if item.get("kind") == "commit":
            # canvas 查询/导出 button; ``params`` narrows the option map to the
            # controls belonging to this tab (commit_type 2).  A type-5 export
            # button maps ``targets`` (already-built element names) to their
            # model UUIDs so the product knows which table/model to export.
            wanted = set(item.get("params") or [])
            chosen = [(name, uid) for name, uid in params if not wanted or name in wanted]
            targets = []
            for tname in item.get("targets") or []:
                tmodel = models.get(tname)
                if tmodel is None:
                    raise ValueError("commit target not found before button: %s" % tname)
                targets.append((G.val(G.get(tmodel, "id")), tname))
            node = make_commit(item, chosen, bihome, targets)
        else:
            node = make_element(item, qref_i, ct_i, bihome)
        depth += 3
        if G.get(node, "id") is not None:
            # 11.0 element nodes carry their own UUID; cloned donors would
            # otherwise share one id across several elements
            G.set_(node, "id", G.S(str(uuid.uuid4())))
        mdl = G.get(node, "model")
        G.set_(mdl, "depth", G.SH(depth))
        if G.get(mdl, "id") is None:
            G.set_(mdl, "id", G.S(str(uuid.uuid4())))
        elems.append((item["name"], node))
        models[item["name"]] = G.get(node, "model")
        if item.get("kind") in FILTER_KINDS:
            filter_names.append(item["name"])
        if item.get("kind") in ("list", "date", "filterlist", "tree",
                                "combo", "textparam") and not filter_bar \
                and item.get("page_param", True) is not False:
            # the page parameter is named after the *query* parameter; the
            # element keeps its own name (same-name would raise
            # InvalidDependenceException on the server).
            pname = item.get("param") or item["name"]
            params.append((pname, G.val(G.get(mdl, "id"))))
            defaults = item.get("values")
            if isinstance(defaults, str):
                defaults = [defaults]
            if defaults is None:
                default = param_value(item)
                defaults = [] if default in (None, "") else [default]
            param_infos.append(INFO_PARAM_INFO(
                pname, item.get("col"),
                values=[str(v) for v in defaults] or None,
                multi=bool(item.get("multi", item.get("kind") == "list")),
                dtype=int(item.get("dtype", 2))))
        leaves["Element/%s.element" % item["name"]] = G.INFO(I_INFO_FILE, [("changeTS", G.L(ts))])
    if param_infos:
        G.set_(base, "params", G.ARR(param_infos))

    commit = spec.get("commit")
    if commit:
        # A factory ``CommitElem`` can carry an empty ``selectedOptions`` map
        # (see 工艺节拍/发总 的 提交1): the button still issues CommitReq and
        # refreshes the page.  Do not drop it just because every filter control
        # uses ``page_param:false``.
        commit = dict(commit)
        if not commit.get("pos"):
            commit = _auto_button_spec(commit, _anchor_model(models, filter_names), width)
        else:
            commit = _with_default_size(commit, BUTTON_DEFAULT_SIZE)
        node = filterbar.make_commit(commit) if filter_bar else make_commit(commit, params, bihome)
        depth += 3
        if G.get(node, "id") is not None:
            G.set_(node, "id", G.S(str(uuid.uuid4())))
        mdl = G.get(node, "model")
        G.set_(mdl, "depth", G.SH(depth))
        if G.get(mdl, "id") is None:
            G.set_(mdl, "id", G.S(str(uuid.uuid4())))
        elems.append((commit["name"], node))
        models[commit["name"]] = G.get(node, "model")
        leaves["Element/%s.element" % commit["name"]] = G.INFO(I_INFO_FILE, [("changeTS", G.L(ts))])

    tabs = spec.get("tabs") or []
    if tabs:
        group_names = []
        for number, tab in enumerate(tabs, start=1):
            names = list(tab["elements"])
            group = load_page_element(os.path.join(bihome, TAB_DONOR), TAB_DONOR_GROUP)
            gmodel = G.get(group, "model")
            gname = "分组%d" % number
            G.set_(gmodel, "name", G.S(gname))
            G.set_(gmodel, "subs", G.ARR([G.S(n) for n in names]))
            bbox = _bbox(names, models)
            G.set_(gmodel, "pos", G.PT(bbox[0], bbox[1]))
            G.set_(gmodel, "size", G.DIM(bbox[2], bbox[3]))
            elems.append((gname, group))
            group_names.append(gname)

        bar = load_page_element(os.path.join(bihome, TAB_DONOR), TAB_DONOR_TAB)
        tmodel = G.get(bar, "model")
        G.set_(tmodel, "name", G.S(spec.get("tabs_name", "页签")))
        G.set_(tmodel, "subs", G.ARR([G.S(n) for n in group_names]))
        G.set_(tmodel, "alias", G.ARR([G.S(t.get("label", "页签%d" % i)) for i, t in enumerate(tabs, 1)]))
        # User standard: tab labels sit at the top-left.  Factory tabs use
        # ``dir=0``, ``tabStyle=0``, left/top=0; the old donor value 5 was a
        # different caption arrangement.
        G.set_(tmodel, "dir", G.SH(int(spec.get("tab_dir", 0))))
        if G.get(tmodel, "tabStyle") is not None:
            G.set_(tmodel, "tabStyle", G.BY(int(spec.get("tab_style", 0))))
        for key in ("left", "top", "right", "bottom"):
            if G.get(tmodel, key) is not None:
                G.set_(tmodel, key, G.I(int(spec.get("tab_" + key, 0))))
        bbox = _bbox(group_names, {n: G.get(e, "model") for n, e in elems if n in group_names})
        G.set_(tmodel, "pos", G.PT(bbox[0], bbox[1] - 34))
        G.set_(tmodel, "size", G.DIM(bbox[2], bbox[3] + 34))
        elems.append((spec.get("tabs_name", "页签"), bar))

    G.set_(base, "elems", G.MAP_STD(elems))

    if spec.get("filter_panel"):
        names = [n for n, _ in elems if n in spec.get("filter_names", [])]
        G.set_(base, "hasFilterArea", G.B(True))
        G.set_(base, "filterArea", G.BY(2))
        G.set_(base, "filterAreaSize", G.I(257))
        G.set_(base, "commitType", G.I(0))
        G.set_(base, "filterAreaElems", G.ARR([G.S(n) for n in names]))
    elif filter_bar:
        # A filter bar (like 报告页面/发动机节拍详细数据.jar): the filters are
        # ordinary canvas elements pinned to the top; filterArea=1 says "draw
        # them as a bar", hasFilterArea stays false and the page-level
        # commitType is -1 (each filter commits through its own element).
        for key, value in (("hasFilterArea", G.B(False)), ("filterArea", G.BY(1)),
                           ("filterAreaSize", G.I(0)), ("commitType", G.I(-1)),
                           ("filterAreaUseScale", G.B(True)),
                           ("filterAreaShowSep", G.B(True))):
            G.set_(base, key, value)

    if not live:
        # query snapshot lives inside the page: /Dashboard/__template__/<q>.eqry
        payload = build_query_payload(query_name, spec["data"]["columns"], spec["data"]["rows"])
        leaves["Dashboard/__template__/%s.eqry" % query_name] = info_file(payload, ts)
    G.set_(G.get(base, "qryRoot"), "children", G.MAP_STD(_folder_children(leaves)))
    return G.serialize(base)


def build_meta(name: str, page_id: str, width: int, height: int, user: str = "admin",
               extra_infos=None) -> bytes:
    ref = G.ASSETREF(16640, "__template__/%s/%s" % (page_id, name))
    info_data = G.INFO(I_INFO_DATA, [
        ("deviceType", G.S("pc")),
        ("image", G.S("template_path/%s.png" % page_id)),
        ("ver", G.S("10.2")),
        ("size", G.DIM(width, height)),
        ("name", G.S(name)),
        ("layoutType", G.BY(1)),
        ("id", G.S(page_id)),
        ("db", G.ASSETREF(16640, "__template__/%s/%s" % (page_id, name))),
    ])
    entries = [
        ("over", G.B(True)),
        ("infoMap", G.MAP_STD([("info", info_data)])),
        ("jname", G.S(name)),
        ("renameMap", G.MAP_STD([])),
        ("infos", G.ARR([G.INFO(I_ASSET_INFO, [
            ("ver", G.S("10.2")),
            ("ref", G.ASSETREF(16640, "__template__/%s/%s" % (page_id, name))),
            ("deps", G.ARR([])),
            ("selected", G.B(True)),
        ])] + list(extra_infos or []))),
        ("warningMsgs", G.ARR([])),
    ]
    return G.serialize(G.INFO(I_META_INFO, entries))


def page_id_for(name: str, env: str = "本地") -> str:
    """10.2 页面 id（也是 bihome 的目录名）：以执行环境开头，本地/工厂分开。"""
    return "%s_%s_%d_%d" % (env, name, now_ms(), 32)


def build_jar(spec, out_path: str, bihome: str = DEFAULT_BIHOME) -> dict:
    name = spec["name"]
    width, height = spec.get("size", [1000, 700])
    pid = spec.get("id") or page_id_for(name)
    data = spec.get("data", {})
    live_mode = data.get("mode") == "live"
    queries = data.get("queries")

    spec = dict(spec)
    spec["data"] = dict(data)

    conn_path = data.get("connection")
    conn_id = data.get("connectionId")
    query_entries = []
    live = None
    column_types = {}
    rows = []

    if queries and not live_mode:
        raise ValueError("data.queries 需要 mode=live")
    if queries:
        refs, type_maps = [], []
        for index, item in enumerate(queries):
            columns = bindings.columns_for(item)
            qname = item["name"]
            folder = item.get("folder") or name
            qpath = "%s/%s" % (folder, qname)
            qid = str(uuid.uuid4())
            ref = G.ASSETREF(16897, qpath, qid) if live_mode else query_ref(qname)
            refs.append(ref)
            type_maps.append({c["name"]: c["type"] for c in columns})
            if live_mode:
                body = query.encode_query_entry(query.sql_query_entries(
                    item["sql"], columns, conn_path, conn_id, qid,
                    params=item.get("params")))
                query_entries.append(("Query-16897-%s" % qpath, body))
        live = refs if live_mode else None
        column_types = type_maps
        query_name = queries[0]["name"]
        spec["data"]["columns"] = queries[0].get("columns", [])
        spec["data"]["rows"] = []
    else:
        query_name = data.get("name") or name
        columns, rows = resolve_data(spec)
        spec["data"]["columns"] = columns
        spec["data"]["rows"] = rows
        column_types = {c["name"]: c.get("type", "string") for c in columns}
        if live_mode:
            qpath = "%s/%s" % (data.get("folder") or name, query_name)
            qid = str(uuid.uuid4())
            live = G.ASSETREF(16897, qpath, qid)
            body = query.encode_query_entry(query.sql_query_entries(
                data["sql"], columns, conn_path, conn_id, qid,
                params=data.get("params")))
            query_entries.append(("Query-16897-%s" % qpath, body))

    bindings.check_elements(spec, type_maps if queries else [column_types])
    page = build_page(spec, query_name, column_types, bihome, live=live)

    extra = None
    if live_mode:
        refs = live if isinstance(live, list) else [live]
        extra = [G.INFO(I_ASSET_INFO, [
            ("ver", G.S("10.2")),
            ("ref", ref),
            ("deps", G.ARR([G.ASSETREF(16903, conn_path, conn_id)])),
            ("selected", G.B(True)),
        ]) for ref in refs]

    meta = build_meta(name, pid, width, height, spec.get("user", "admin"), extra_infos=extra)
    image = png.solid(max(32, width // 4), max(32, height // 4))

    entries = [
        ("metaInfo", meta),
        ("template_path/%s.png" % pid, image),
        ("Dashboard-16640-__template__/%s/%s" % (pid, name), page),
    ]
    entries[1:1] = query_entries
    _write_zip(out_path, entries)
    return {
        "jar": os.path.abspath(out_path),
        "page_id": pid,
        "page_bytes": len(page),
        "meta_bytes": len(meta),
        "elements": [e["name"] for e in spec.get("elements", [])],
        "queries": [q["name"] for q in queries] if queries else [query_name],
        "rows": len(rows),
    }


def _write_zip(path: str, entries):
    import zipfile

    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=time.localtime()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.flag_bits |= 0x800  # UTF-8 names, like the product does
            info.external_attr = 0o600 << 16
            zf.writestr(info, data)
    return path


# --------------------------------------------------------------------------
# data helpers
# --------------------------------------------------------------------------
DEFAULT_MYSQL = {
    "container": "local-mysql84",
    "database": "vividime",
    "user": "root",
    "password": "123456",
}


def mysql_query(sql: str, container: str = None, database: str = None,
                user: str = None, password: str = None):
    """Run a read-only query through the local MySQL container, return (header, rows).

    The container is the one described in docs/Mac本地环境.md.  Using ``docker exec``
    keeps the tool dependency-free (no JDBC/driver needed) and works with the
    exact server the dashboards are built from.
    """
    import subprocess

    conf = dict(DEFAULT_MYSQL)
    for key, value in (("container", container), ("database", database),
                       ("user", user), ("password", password)):
        if value:
            conf[key] = value
    statement = "use `%s`;\n%s" % (conf["database"], sql.strip().rstrip(";"))
    cmd = ["docker", "exec", conf["container"], "mysql", "-u" + conf["user"],
           "-p" + conf["password"], "--batch", "--raw",
           "--default-character-set=utf8mb4", "-e", statement]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("mysql query failed: %s" % (proc.stderr.strip() or proc.stdout.strip()))
    lines = [line for line in proc.stdout.splitlines() if line != ""]
    if not lines:
        return [], []
    header = lines[0].split("\t")
    rows = []
    for line in lines[1:]:
        cells = line.split("\t")
        rows.append([None if cell == "NULL" else cell for cell in cells])
    return header, rows


def resolve_data(spec):
    """Return (columns, rows) for a spec, running ``data.sql`` when present.

    In ``live`` mode the page queries the database itself, so no rows are
    needed at build time: the declared columns are used as-is.
    """
    data = spec.get("data") or {}
    columns = data.get("columns")
    rows = data.get("rows")
    if data.get("mode") == "live":
        if not columns:
            raise ValueError("live mode needs data.columns (the query output columns)")
        return bindings.columns_for(data), []
    if data.get("sql"):
        header, raw_rows = mysql_query(
            data["sql"],
            container=data.get("container"),
            database=data.get("database"),
            user=data.get("user"),
            password=data.get("password"),
        )
        columns = infer_columns(header, raw_rows)
        rows = raw_rows
    if columns is None:
        raise ValueError("spec.data needs either columns/rows or sql")
    if rows is None:
        rows = []
    limit = data.get("limit")
    if limit:
        rows = rows[:int(limit)]
    return bindings.columns_for({"columns": columns}), rows


def load_rows(path: str):
    """Read a TSV/CSV file that starts with a header line."""
    with open(path, "r", encoding="utf-8-sig") as fh:
        lines = [line.rstrip("\n") for line in fh if line.strip()]
    if not lines:
        return [], []
    sep = "\t" if "\t" in lines[0] else ","
    header = lines[0].split(sep)
    rows = [line.split(sep) for line in lines[1:]]
    return header, rows


def infer_columns(header, rows):
    columns = []
    for idx, name in enumerate(header):
        values = [r[idx] for r in rows if idx < len(r) and r[idx] != ""]
        logical = "string"
        if values and all(_looks_number(v) for v in values):
            logical = "number"
        columns.append({"name": name, "label": name, "type": logical,
                        "dim": logical in ("string", "date", "bool")})
    return columns


def _looks_number(value: str) -> bool:
    try:
        float(value)
        return True
    except ValueError:
        return False
