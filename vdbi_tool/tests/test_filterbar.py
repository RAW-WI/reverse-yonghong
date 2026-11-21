"""filterbar 模板与 build_page(filter_bar) 的结构自测。

运行： python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from vdbi import build, filterbar as FB, g5io as G  # noqa: E402

ASSET_ID = "6c64c7b8-4c07-4f6f-817b-7d9369b4cf36"
QREF = G.ASSETREF(16897, "质量数据/型砂分析明细查询", ASSET_ID)
COLS = ["序号", "生产线", "检测类型", "检测日期", "数值"]


def _model(node):
    return G.get(node, "model")


def _col_name(node):
    inner = G.get(G.get(G.get(_model(node), "fqinfo"), "col"), "col")
    return G.to_py(G.get(inner, "name"))


class FilterBarTemplateTest(unittest.TestCase):
    def test_templates_load(self):
        for kind in ("filterlist", "date", "commit"):
            node = FB.load(kind)
            self.assertIsNotNone(node, kind)
            self.assertIsNotNone(G.get(node, "model"), kind)

    def test_make_filter_binds_src_and_col(self):
        node = FB.make_filter("filterlist",
                              {"name": "产线过滤", "title": "铸造产线",
                               "col": "生产线", "pos": [16, 56], "size": [236, 34]},
                              QREF)
        self.assertEqual(G.val(G.get(_model(node), "name")), "产线过滤")
        self.assertEqual(_col_name(node), "生产线")
        self.assertEqual(G.val(G.get(G.get(_model(node), "fqinfo"), "src")),
                         G.val(QREF))
        attrs = G.get(_model(node), "attrs")
        self.assertTrue(G.val(G.get(attrs, "submit")))
        self.assertTrue(G.val(G.get(attrs, "drop")))
        self.assertFalse(G.val(G.get(attrs, "single")))

    def test_make_filter_date(self):
        node = FB.make_filter("date",
                              {"name": "日期过滤", "title": "检测日期",
                               "col": "检测日期", "col_type": "date",
                               "pos": [516, 56], "size": [236, 34]},
                              QREF)
        self.assertEqual(_col_name(node), "检测日期")

    def test_make_commit(self):
        node = FB.make_commit({"name": "查询", "label": "查 询",
                               "pos": [770, 56], "size": [88, 34]})
        model = _model(node)
        self.assertEqual(G.val(G.get(model, "data")), "查 询")
        info = G.get(model, "commitModels")[1][0]
        self.assertEqual(G.val(G.get(info, "commitType")), 2)


class FilterBarPageTest(unittest.TestCase):
    def test_page_scalars_and_commit(self):
        spec = {
            "name": "筛选条测试", "size": [1600, 900], "filter_bar": True,
            "elements": [
                {"kind": "text", "name": "标题", "text": "测试",
                 "pos": [16, 10], "size": [520, 30]},
                {"kind": "barfilter", "filter": "filterlist", "name": "产线过滤",
                 "title": "铸造产线", "col": "生产线", "pos": [16, 56],
                 "size": [236, 34]},
                {"kind": "table", "name": "明细表", "pos": [16, 104],
                 "size": [1330, 760], "cols": list(COLS)},
            ],
            "commit": {"name": "查询", "label": "查 询",
                       "pos": [770, 56], "size": [88, 34]},
        }
        ct = {c: "string" for c in COLS}
        raw = build.build_page(spec, "型砂分析明细查询", ct,
                               build.DEFAULT_BIHOME, live=QREF)
        entries = G.parse(raw)[2]
        page = G.INFO(build.I_DASHBOARD, entries)
        self.assertFalse(G.val(G.get(page, "hasFilterArea")))
        self.assertEqual(G.val(G.get(page, "filterArea")), 1)
        self.assertEqual(G.val(G.get(page, "commitType")), -1)
        self.assertIsNone(G.get(page, "filterAreaElems"))

        elems = dict(G.map_dict(G.get(page, "elems")))
        self.assertIn("产线过滤", elems)
        self.assertEqual(_col_name(elems["产线过滤"]), "生产线")
        table = _model(elems["明细表"])
        self.assertIsNone(G.get(table, "exc"))          # 筛选依赖边的前提
        self.assertEqual(len(G.get(G.get(table, "qinfos")[1][0], "cols")[1]),
                         len(COLS))


if __name__ == "__main__":
    unittest.main()
