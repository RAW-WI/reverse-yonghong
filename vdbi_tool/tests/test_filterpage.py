"""filterpage.build_filter_page 的结构自测。

运行： python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from vdbi import build, filterpage as FP, g5io as G  # noqa: E402

BIHOME = build.DEFAULT_BIHOME
ASSET_ID = "6c64c7b8-4c07-4f6f-817b-7d9369b4cf36"
QUERY = {"name": "型砂分析明细查询", "folder": "质量数据",
         "assetId": ASSET_ID,
         "columns": {"生产线": "string", "检测类型": "string",
                     "检测时间": "date", "数值": "number"}}
COLS = ["生产线", "检测类型", "检测时间", "数值"]


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def _names(node):
    return [x[1] for x in node[1]] if node is not None and node[0] == "arr" else []


def _filter_col(node):
    holder = G.get(G.get(node, "model"), "fqinfo")
    inner = G.get(G.get(holder, "col"), "col")
    return G.to_py(G.get(inner, "name"))


def _filter_src(node):
    holder = G.get(G.get(node, "model"), "fqinfo")
    return G.val(G.get(holder, "src"))


def _tab_of(entries):
    gl = dict(entries)["gridLayout"]
    tab = FP._tab_info(gl)
    return gl, tab


def _spec(tmp, name="画布筛选生成测试", filters=3, tabs=None, elements=None):
    elements = elements or [
        {"kind": "text", "name": "标题", "pos": [300, 20], "size": [300, 34],
         "text": "型砂分析"},
        {"kind": "table", "name": "明细表", "pos": [300, 70], "size": [1250, 700],
         "title": "滚动表格", "cols": list(COLS)},
    ]
    flt = [{"kind": "filterlist", "title": t, "col": c,
            "pos": [24, 67 + i * 164], "size": [240, 150]}
           for i, (t, c) in enumerate([("铸造产线", "生产线"),
                                       ("检测类型", "检测类型"),
                                       ("检测时间", "检测时间")][:filters])]
    spec = {"name": name, "size": [1600, 900],
            "out": os.path.join(tmp, "%s.db" % name),
            "elements": elements,
            "tabs": tabs if tabs is not None else [
                {"label": "型砂明细", "elements": ["标题", "明细表"]}],
            "filters": flt}
    return spec


class FilterPageTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    # ---------------------------------------------------------------- structure
    def test_db_decodes_and_keeps_tab_layout(self):
        res = FP.build_filter_page(_spec(self.tmp), BIHOME, [QUERY])
        self.assertTrue(os.path.isfile(res["db"]))
        self.assertTrue(res["ok"], res["problems"])

        raw = _read(res["db"])
        entries = G.decode_db(raw)
        top = dict(entries)
        # 往返可再序列化（zlib 层 + 条目流稳定）
        self.assertEqual(G.encode_db(entries), raw)

        # 1) gridLayout 仍是 DBTabLayout，且只有一个 elems 字段（不能是 DBGridLayout）
        gl = top["gridLayout"]
        self.assertEqual(G.cls_of(gl), "g5.db.layout.DBTabLayout")
        self.assertEqual([k for k, _v in G.entries(gl)], ["elems"])
        tab = FP._tab_info(gl)
        self.assertEqual(G.cls_of(tab), "g5.db.layout.TabInfo")

        # 2) TabInfo.tabs / titles 指向我们的元素
        tabs = G.map_dict(G.get(tab, "tabs"))
        self.assertEqual(list(tabs), ["型砂明细"])
        self.assertEqual(_names(tabs["型砂明细"]), ["标题", "明细表"])
        self.assertEqual(_names(G.get(tab, "titles")), ["型砂明细"])

        # 3) elems 含自己的元素 + 3 个 FilterListElem
        elems = G.map_dict(top["elems"])
        for name in ("标题", "明细表", "listFilter1", "listFilter2", "listFilter3"):
            self.assertIn(name, elems)
        got_filters = [n for n, v in elems.items() if G.is_info(v, FP.I_FILTERLIST_ELEM)]
        self.assertEqual(sorted(got_filters),
                         ["listFilter1", "listFilter2", "listFilter3"])
        self.assertEqual(G.cls_of(elems["明细表"]), "g5.db.elem.TableElem")
        self.assertEqual(G.cls_of(elems["标题"]), "g5.db.elem.TextElem")

        # 4) 三个筛选项：title / fqinfo.col / fqinfo.src 全部改写
        for name, title, col in (("listFilter1", "铸造产线", "生产线"),
                                 ("listFilter2", "检测类型", "检测类型"),
                                 ("listFilter3", "检测时间", "检测时间")):
            model = G.get(elems[name], "model")
            self.assertEqual(G.to_py(G.get(model, "title")), title)
            self.assertTrue(G.to_py(G.get(model, "showTitle")))
            self.assertEqual(_filter_col(elems[name]), col)
            src = _filter_src(elems[name])
            self.assertEqual(src["type"], 16897)
            self.assertEqual(src["path"], "质量数据/型砂分析明细查询")
            self.assertEqual(src["assetId"], ASSET_ID)
            self.assertTrue(G.to_py(G.get(G.get(model, "attrs"), "submit")))

        # 4b) 页面内元素 id 唯一（模板元素会被反复克隆）
        ids = [G.to_py(G.get(v, "id")) for v in elems.values() if G.get(v, "id")]
        self.assertEqual(len(ids), len(set(ids)), ids)

        # 5) 筛选面板顺序 + 画布尺寸 + 查询引用
        self.assertEqual(_names(top["filterAreaElems"]),
                         ["listFilter1", "listFilter2", "listFilter3"])
        self.assertEqual(G.val(top["usize"]), (1600, 900))
        self.assertEqual(G.to_py(top["layoutType"]), 2)
        self.assertTrue(G.to_py(top["hasFilterArea"]))
        self.assertEqual(res["elements"]["明细表"], "g5.db.elem.TableElem")

        # 6) 数据元素引用已部署查询（16897），表格列被改名
        qinfos = G.get(G.get(elems["明细表"], "model"), "qinfos")
        qi = qinfos[1][0]
        self.assertEqual(G.val(G.get(qi, "src"))["path"], "质量数据/型砂分析明细查询")
        names = _walk_colinfo_names(qi)
        for col in COLS:
            self.assertIn(col, names)

        # 7) qryRoot 每个元素一条 /Element/<name>.element（InfoFile #722）
        qr = top["qryRoot"]
        children = G.map_dict(G.get(qr, "children"))
        self.assertEqual(sorted(children), ["Dashboard", "Element"])
        leaves = G.map_dict(G.get(children["Element"], "children"))
        self.assertEqual(sorted(leaves),
                         sorted(["标题.element", "明细表.element",
                                 "listFilter1.element", "listFilter2.element",
                                 "listFilter3.element"]))
        for leaf in leaves.values():
            self.assertTrue(G.is_info(leaf, build.I_INFO_FILE))
            self.assertIsNotNone(G.get(leaf, "changeTS"))

    def test_multiple_tabs(self):
        tabs = [{"label": "总览", "elements": ["标题"]},
                {"label": "明细", "elements": ["明细表"]},
                {"label": "筛选", "elements": ["listFilter1"]}]
        res = FP.build_filter_page(_spec(self.tmp, tabs=tabs), BIHOME, [QUERY])
        entries = G.decode_db(_read(res["db"]))
        _gl, tab = _tab_of(entries)
        got = G.map_dict(G.get(tab, "tabs"))
        self.assertEqual(list(got), ["总览", "明细", "筛选"])
        self.assertEqual(_names(got["总览"]), ["标题"])
        self.assertEqual(_names(got["明细"]), ["明细表"])
        self.assertEqual(_names(got["筛选"]), ["listFilter1"])
        self.assertEqual(_names(G.get(tab, "titles")), ["总览", "明细", "筛选"])

    # ---------------------------------------------------------------------- jar
    def test_jar_packaging(self):
        spec = _spec(self.tmp, name="画布筛选Jar测试")
        spec["elements"] = [{"kind": "text", "name": "标题", "pos": [10, 10],
                             "size": [200, 30], "text": "纯文本页"}]
        spec["tabs"] = [{"label": "页签1", "elements": ["标题"]}]
        spec["filters"] = []
        jar = os.path.join(self.tmp, "out.jar")
        res = FP.build_filter_page(spec, BIHOME, [], jar_path=jar)
        self.assertTrue(res["ok"], res["problems"])
        self.assertTrue(os.path.isfile(jar))

        with zipfile.ZipFile(jar) as zf:
            names = zf.namelist()
            self.assertEqual(len(names), 3)
            self.assertEqual(names[0], "metaInfo")
            self.assertEqual(names[1], "template_path/%s.png" % res["page_id"])
            page_entry = "Dashboard-16640-__template__/%s/%s" % (
                res["page_id"], spec["name"])
            self.assertEqual(names[2], page_entry)
            meta = G.parse(zf.read("metaInfo"))
            page = G.parse(zf.read(page_entry))

        self.assertEqual(G.cls_of(page), "g5.db.Dashboard")
        info = G.map_dict(G.get(meta, "infoMap"))["info"]
        self.assertEqual(G.cls_of(meta), "g5.dep.MetaInfo")
        self.assertEqual(G.to_py(G.get(info, "id")), res["page_id"])
        self.assertEqual(G.to_py(G.get(info, "name")), spec["name"])
        self.assertEqual(G.to_py(G.get(info, "layoutType")), 2)
        self.assertEqual(G.val(G.get(info, "size")), (1600, 900))

        db_entries = G.decode_db(_read(res["db"]))
        self.assertEqual(list(G.map_dict(G.get(page, "elems"))),
                         list(G.map_dict(dict(db_entries)["elems"])))
        self.assertEqual(G.cls_of(G.get(page, "gridLayout")),
                         "g5.db.layout.DBTabLayout")
        # 页面条目能按短索引整段往返
        self.assertEqual(G.parse(G.serialize(page)), page)

    # -------------------------------------------------------------- live query
    def test_live_query_selection(self):
        q2 = {"path": "其他/补充查询", "assetId": "aaaa-bbbb"}
        spec = _spec(self.tmp)
        spec["elements"] = [
            {"kind": "table", "name": "明细表", "pos": [300, 70],
             "size": [600, 300], "cols": list(COLS), "query": 1},
            {"kind": "table", "name": "明细表2", "pos": [900, 70],
             "size": [600, 300], "cols": list(COLS), "query": "型砂分析明细查询"},
        ]
        spec["filters"] = [{"kind": "filterlist", "title": "产线", "col": "生产线",
                            "query": 0}]
        spec["tabs"] = [{"label": "t", "elements": ["明细表", "明细表2", "listFilter1"]}]
        res = FP.build_filter_page(spec, BIHOME, [QUERY, q2])
        self.assertTrue(res["ok"], res["problems"])
        elems = G.map_dict(dict(G.decode_db(_read(res["db"])))["elems"])
        qi = G.get(G.get(elems["明细表"], "model"), "qinfos")[1][0]
        self.assertEqual(G.val(G.get(qi, "src"))["path"], "其他/补充查询")
        qi2 = G.get(G.get(elems["明细表2"], "model"), "qinfos")[1][0]
        self.assertEqual(G.val(G.get(qi2, "src"))["path"], "质量数据/型砂分析明细查询")
        self.assertEqual(_filter_src(elems["listFilter1"])["path"],
                         "质量数据/型砂分析明细查询")
        self.assertEqual(_names(G.get(FP._tab_info(
            dict(G.decode_db(_read(res["db"])))["gridLayout"]), "titles")),
            ["t"])

    def test_live_queries_accepted_shapes(self):
        base = _spec(self.tmp, name="查询形态测试")
        for i, lq in enumerate(("质量数据/型砂分析明细查询",
                                {"path": "质量数据/型砂分析明细查询",
                                 "assetId": ASSET_ID},
                                {"质量数据/型砂分析明细查询": {"assetId": ASSET_ID}})):
            base["out"] = os.path.join(self.tmp, "shape%d.db" % i)
            res = FP.build_filter_page(base, BIHOME, lq)
            self.assertTrue(res["ok"], (lq, res["problems"]))
            self.assertEqual(res["queries"], ["质量数据/型砂分析明细查询"])

    # ---------------------------------------------------------------- validation
    def test_invalid_specs(self):
        cases = []
        s = _spec(self.tmp, name="缺col")
        s["out"] = os.path.join(self.tmp, "a.db")
        s["filters"] = [{"kind": "filterlist", "title": "x"}]
        cases.append((s, "col"))
        s = _spec(self.tmp, name="坏页签")
        s["out"] = os.path.join(self.tmp, "b.db")
        s["tabs"] = [{"label": "t", "elements": ["不存在的元素"]}]
        cases.append((s, "不存在的元素"))
        s = _spec(self.tmp, name="坏查询")
        s["out"] = os.path.join(self.tmp, "c.db")
        s["elements"][0] = {"kind": "table", "name": "表", "cols": ["a"],
                            "query": "no-such-query"}
        cases.append((s, "未知查询"))
        for spec, needle in cases:
            with self.assertRaises(FP.FilterPageError) as ctx:
                FP.build_filter_page(spec, BIHOME, [QUERY])
            self.assertIn(needle, str(ctx.exception))

    def test_dbgridlayout_skeleton_rejected(self):
        """把骨架换成 DBGridLayout 必须被拒绝（否则服务端 ClassCastException）。"""
        entries = G.decode_db(_read(FP.skeleton_path(BIHOME)))
        page = G.parse(_read(os.path.join(HERE, "vdbi", "templates", "page_base.bin")))
        grid = G.get(page, "gridLayout")
        self.assertEqual(G.cls_of(grid), "g5.db.layout.DBGridLayout")
        bad = [(k, v) for k, v in entries if k != "gridLayout"] + [("gridLayout", grid)]
        bad_path = os.path.join(self.tmp, "dbgrid.db")
        with open(bad_path, "wb") as fh:
            fh.write(G.encode_db(bad))
        spec = _spec(self.tmp, name="坏骨架")
        spec["out"] = os.path.join(self.tmp, "d.db")
        spec["skeleton"] = bad_path
        with self.assertRaises(FP.FilterPageError) as ctx:
            FP.build_filter_page(spec, BIHOME, [QUERY])
        self.assertIn("110099999", str(ctx.exception))
        self.assertIn("DBTabLayout", str(ctx.exception))

    def test_output_is_json_serialisable(self):
        res = FP.build_filter_page(_spec(self.tmp), BIHOME, [QUERY])
        text = json.dumps(res, ensure_ascii=False)
        self.assertIn("明细表", text)
        self.assertEqual(res["problems"], [])

        # 显式关掉 usize 时保持与已验证的最小克隆（型砂分析T.db）一致
        spec = _spec(self.tmp, name="无usize测试")
        spec["usize"] = False
        res2 = FP.build_filter_page(spec, BIHOME, [QUERY])
        top2 = dict(G.decode_db(_read(res2["db"])))
        self.assertNotIn("usize", top2)
        self.assertEqual(G.cls_of(top2["gridLayout"]),
                         "g5.db.layout.DBTabLayout")


def _walk_colinfo_names(node):
    """递归收集所有 #8 ColInfo 的 name（表格 qi.cols 里的列）。"""
    out = []

    def walk(n):
        if not isinstance(n, tuple):
            return
        if n and n[0] == "info":
            if n[1] == build.I_COLINFO:
                nm = G.get(n, "name")
                if nm is not None and nm[0] == "str":
                    out.append(nm[1])
            for _k, v in n[2]:
                walk(v)
        elif n and n[0] == "arr":
            for x in n[1]:
                walk(x)
        elif n and n[0] in ("map16", "map22"):
            for _k, v in n[1]:
                walk(v)

    walk(node)
    return out


if __name__ == "__main__":
    unittest.main()
