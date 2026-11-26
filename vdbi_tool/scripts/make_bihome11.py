"""Build an 11.0 donor library from a factory resource-export jar.

The 10.2 builder reads element prototypes from a local ``bihome``.  The 11.0
builder instead uses real 11.0 elements taken from a resource-export jar
(default: the factory ``工艺管理中心.jar``).  The output directory
``vdbi_tool/vdbi/bihome11`` is a *synthetic* bihome:

    dashboard/__component__/<pattern>/*.db     # chart/text/table/image donors
    dashboard/__typical_function_demonstration_file__/__filter_data_file__.db
    dashboard/__typical_function_demonstration_file__/__chart_file__.db
    templates/page_base.bin                    # cleared 11.0 dashboard
    templates/param_list.bin
    templates/param_combo.bin
    templates/param_date.bin

Run it once after exporting a new factory resource bundle:

    cd vdbi_tool
    PYTHONPATH=. python3 scripts/make_bihome11.py
"""
from __future__ import annotations

import argparse
import os
import sys
import zipfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from vdbi import g5io as G  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEFAULT_DONOR = os.path.join(
    REPO, "报告页面", "工厂已有页面导出", "资源导出", "工艺管理中心.jar")
DEFAULT_OUT = os.path.join(REPO, "vdbi_tool", "vdbi", "bihome11")

RS = "R2_P010 HE三期可视化开发项目"


def _page_entry(names, rel):
    suffix = "Dashboard-16640-" + RS + "/" + rel.replace("\\", "/")
    for n in names:
        if n == suffix or n.endswith("/" + rel.replace("\\", "/")):
            return n
    raise KeyError("dashboard not found: " + rel)


def _elem(donor_zip, names, rel, name):
    n = G.parse(donor_zip.read(_page_entry(names, rel)), hints=2)
    return (G.map_dict(G.get(n, "elems")) or {})[name]


def _write_component(out, pattern, element):
    d = os.path.join(out, "dashboard", "__component__", pattern)
    os.makedirs(d, exist_ok=True)
    entries = [("elems", G.MAP_STD([("one", element)])),
               ("ver", G.S("11.0")), ("releaseVer", G.S("11.0.6b"))]
    with open(os.path.join(d, "one.db"), "wb") as fh:
        fh.write(G.encode_db(entries, hints=2))


def _write_page(path, elems):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    entries = [("elems", G.MAP_STD(list(elems.items()))),
               ("ver", G.S("11.0")), ("releaseVer", G.S("11.0.6b"))]
    with open(path, "wb") as fh:
        fh.write(G.encode_db(entries, hints=2))


def build_bihome(donor_jar: str, out: str) -> dict:
    G.set_version_profile("11.0")
    z = zipfile.ZipFile(donor_jar)
    names = z.namelist()

    # donors: real 11.0 elements from the factory export
    chart1 = _elem(z, names, "工艺管理中心/工艺技术管理/工艺节拍/发总/发总", "图表1")        # mtype 1
    chart2 = _elem(z, names, "工艺管理中心/产能规划/P计划产能分析/发动机/发动机", "图表1")     # mtype 2
    chart513 = _elem(z, names, "工艺管理中心/工艺技术管理/工艺节拍/机加/工艺节拍", "图表1")   # mtype 513
    chart528 = _elem(z, names, "工艺管理中心/工装管理/模具管理/后期管理", "图表1")             # mtype 528
    chart4 = _elem(z, names, "工艺管理中心/产能规划/量规产能分析/发动机/发动机", "图表1")       # mtype 4
    table = _elem(z, names, "工艺管理中心/产能规划/产能明细", "图表1")                        # TableElem
    text = _elem(z, names, "工艺管理中心/工艺技术管理/工艺节拍/机加/工艺节拍", "文本1")
    empty = _elem(z, names, "工艺管理中心/人员定额_导入_弹窗", "空白1")
    listp = _elem(z, names, "工艺管理中心/产能规划/P计划产能分析/新能源/电控", "产线名称")
    combo = _elem(z, names, "工艺管理中心/工艺技术管理/工艺节拍/机加/工艺节拍", "产线")
    datep = _elem(z, names, "工艺管理中心/工艺技术管理/工艺节拍/机加/工艺节拍", "日期过滤1")
    textp = _elem(z, names, "工艺管理中心/工艺技术管理/工艺节拍/机加/工艺节拍", "上下料节拍标准")
    # A real 11.0 date TextParam (TextParamModel dtype=13 + DateInput type=13
    # + DateValue def1).  ``textp`` is an integer parameter; using it as the
    # date donor produced an IntegerInput with dtype 13.
    dateparam = _elem(z, names, "工艺管理中心/工艺技术管理/工艺节拍/发总/发总", "工位历史_最小时间")
    commit = _elem(z, names, "工艺管理中心/工艺技术管理/工艺节拍/机加/工艺节拍", "提交1")
    filterlist = _elem(z, names, "工艺管理中心/产能规划/产能明细", "下拉列表过滤1")
    group = _elem(z, names, "工艺管理中心/产能规划/P计划产能分析/发动机/发动机", "组1")
    tab = _elem(z, names, "工艺管理中心/产能规划/P计划产能分析/新能源/电控", "选项卡1")

    _write_component(out, "__Light_Vertical Group Bar Chart__11", chart1)
    _write_component(out, "__Light_Multi Series Bar Chart__11", chart1)
    _write_component(out, "__Light_Bar Line Chart2__11", chart2)
    _write_component(out, "__Light_Multi Beautify Bar__11", chart513)
    _write_component(out, "__Light_Group Pie Chart__11", chart528)
    _write_component(out, "__Light_Scroll Table__11", table)
    _write_component(out, "__Blue_Subtitle1__11", text)
    _write_component(out, "__Blue_Background1__11", empty)

    demo = os.path.join(out, "dashboard", "__typical_function_demonstration_file__")
    _write_page(os.path.join(demo, "__filter_data_file__.db"), {
        "select1": listp, "dateFilter1": datep, "selectList1": filterlist,
        "submit1": commit, "droplist1": combo, "input1": textp, "treeParam1": listp,
    })
    _write_page(os.path.join(demo, "__chart_file__.db"), {"Chart24": chart4})
    _write_page(os.path.join(out, "dashboard", "__Mobile_case_file__", "__Sales_data_analysis__.db"),
                {"group4": group, "tab1": tab})

    tpl = os.path.join(out, "templates")
    os.makedirs(tpl, exist_ok=True)
    for name, element in (
            ("param_list.bin", listp), ("param_combo.bin", combo),
            ("param_date.bin", dateparam),
            ("filter_bar_filterlist.bin", filterlist),
            ("filter_bar_date.bin", datep),
            ("filter_bar_commit.bin", commit)):
        with open(os.path.join(tpl, name), "wb") as fh:
            fh.write(G.serialize(element, hints=2))

    # page shell: a real 11.0 dashboard with elems/params/qryRoot cleared
    base = G.parse(z.read(_page_entry(names, "工艺管理中心/工艺技术管理/工艺节拍/机加/工艺节拍")), hints=2)
    G.set_(base, "elems", G.MAP_STD([]))
    G.set_(base, "params", G.ARR([]))
    G.set_(base, "qryRoot", G.INFO(721, [("children", G.MAP_STD([]))]))
    for key, value in (("hasFilterArea", G.B(False)), ("filterArea", G.BY(1)),
                       ("filterAreaSize", G.I(0)), ("commitType", G.I(-1)),
                       ("filterAreaElems", G.ARR([])), ("filterAreaUseScale", G.B(True)),
                       ("filterAreaShowSep", G.B(True)), ("isFilterAreaFold", G.B(False)),
                       ("filterAreaMobile", G.BY(0)), ("customFilterAreaSize", G.I(-1)),
                       ("filterAreaFmt", ("null",)),
                       # real pages keep a PageSetting (print/page settings);
                       # gridLayout may be null on free-layout pages (产能明细)
                       ("gridLayout", ("null",)),
                       # page-level blocks from the donor page still reference the
                       # donor's elements/queries (图表1/工位节拍/...).  Leaving
                       # them in makes RTDashboard.clearElemFullScreen() NPE when
                       # it looks up elements that no longer exist.
                       ("calcs", G.MAP_STD([])),
                       ("actionParameters", G.ARR([])),
                       ("vAction", G.ARR([]))):
        G.set_(base, key, value)
    nav = G.get(base, "navigation")
    if nav is not None and nav[0] == "info":
        G.set_(nav, "navigationItems", G.ARR([]))
    else:
        G.set_(base, "navigation", ("null",))
    with open(os.path.join(tpl, "page_base.bin"), "wb") as fh:
        fh.write(G.serialize(base, hints=2))

    return {"donor": donor_jar, "out": out, "components": 8, "templates": 7}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--donor", default=DEFAULT_DONOR)
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()
    print(build_bihome(args.donor, args.out))


if __name__ == "__main__":
    main()
