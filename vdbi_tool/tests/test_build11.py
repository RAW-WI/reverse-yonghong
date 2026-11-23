"""Native 11.0 resource-deployment builder (donor-based)."""
import os
import tempfile
import unittest
import zipfile

from vdbi import build11, g5io as G, verify

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DONOR = os.path.join(REPO, "报告页面", "工厂已有页面导出", "资源导出", "工艺管理中心.jar")
BIHOME = os.path.join(REPO, "vdbi_tool", "vdbi", "bihome11")


def _spec():
    return {
        "name": "11页测试",
        "size": [1000, 600],
        "resource_folder": "AI生成",
        "data": {
            "mode": "live",
            "name": "11页测试查询",
            "folder": "测试",
            "connection": "新动力",
            "sql": "select 'A' as 维度, 1 as 度量",
            "columns": [
                {"name": "维度", "logical": "string"},
                {"name": "度量", "logical": "number"},
            ],
        },
        "elements": [
            {"kind": "text", "name": "标题", "text": "11页测试", "pos": [16, 10], "size": [600, 30]},
            {"kind": "chart", "chart": "bar", "name": "图", "pos": [16, 50], "size": [700, 350],
             "x": ["维度"], "y": [{"col": "度量", "agg": "sum", "label": "度量"}]},
            {"kind": "table", "name": "表", "pos": [16, 410], "size": [700, 160],
             "cols": ["维度", "度量"],
             "filters": [{"col": "维度", "op": "eq", "param": "P"}]},
            {"kind": "filterlist", "name": "维度过滤", "col": "维度",
             "pos": [740, 50], "size": [200, 34]},
        ],
        "commit": {"name": "查询", "label": "查 询", "pos": [740, 90], "size": [88, 34]},
    }


@unittest.skipUnless(os.path.isdir(BIHOME) and os.path.exists(DONOR), "11.0 donor library missing")
class Build11Test(unittest.TestCase):
    def test_build_resource_bundle(self):
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "11页测试.jar")
            result = build11.build11_jar(_spec(), out)
            self.assertEqual(result["format"], "resource")
            self.assertTrue(result["page_path"].startswith("R2-按项目/"))
            self.assertTrue(result["query"].startswith("D2-按项目/"))
            self.assertEqual(len(result["connections"]), 2)

            check = verify.verify_jar(out)
            self.assertTrue(check["ok"], check["problems"])
            self.assertEqual(check["wire_profile"], "11.0")
            self.assertEqual(len(check.get("live_queries", [])), 1)

            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                names = z.namelist()
                dash = [n for n in names if n.startswith("Dashboard-16640-R2-按项目/")]
                self.assertEqual(len(dash), 1)
                self.assertEqual(len([n for n in names if n.startswith("Query-16897-D2-按项目/")]), 1)
                self.assertEqual(len([n for n in names if n.startswith("Query-16903-")]), 2)
                self.assertEqual(len([n for n in names if n.startswith("TableStyle-17920-")]), 8)
                self.assertEqual(len([n for n in names if n.startswith("Theme-17408-custom/")]), 1)

                page = G.parse(z.read(dash[0]), hints=2)
                self.assertEqual(G.cname(page[1]), "g5.db.Dashboard")
                self.assertEqual(G.val(G.get(page, "ver")), "11.0")
                self.assertEqual(G.val(G.get(page, "releaseVer")), "11.0.6b")
                self.assertEqual(G.val(G.get(G.get(page, "props"), "id")), result["page_id"])
                elems = G.map_dict(G.get(page, "elems")) or {}
                self.assertEqual(set(elems), {"标题", "图", "表", "维度过滤", "查询"})
                self.assertEqual(G.cname(elems["图"][1]), "g5.db.elem.ChartElem")
                self.assertEqual(G.cname(elems["表"][1]), "g5.db.elem.TableElem")
                table_model = G.get(elems["表"], "model")
                self.assertIsNotNone(G.get(table_model, "filter"))
                filter_map = G.get(table_model, "filterMap0")
                self.assertIsNotNone(filter_map)
                self.assertIn("_M^K_", [k for k, v in filter_map[1]])

                query = G.parse(z.read([n for n in names if n.startswith("Query-16897-")][0]), hints=2)
                self.assertEqual(G.val(G.get(query, "sql")), "select 'A' as 维度, 1 as 度量")
                ref = G.get(query, "ref")
                self.assertIn("新动力", ref[1].get("path", ""))
                self.assertEqual(G.val(G.get(query, "ver")), "11.0")

                for n in names:
                    raw = z.read(n)
                    self.assertEqual(G.serialize(G.parse(raw, hints=2), hints=2), raw, n)

    def test_multi_query_tabs(self):
        spec = _spec()
        spec["name"] = "11页多查询测试"
        spec["data"] = {
            "mode": "live",
            "connection": "新动力",
            "queries": [
                {"name": "查询A", "folder": "测试", "sql": "select 'A' as 维度, 1 as 度量",
                 "columns": [{"name": "维度", "logical": "string"},
                             {"name": "度量", "logical": "number"}]},
                {"name": "查询B", "folder": "测试", "sql": "select 'B' as 维度, 2 as 度量",
                 "columns": [{"name": "维度", "logical": "string"},
                             {"name": "度量", "logical": "number"}]},
            ],
        }
        spec["elements"] = [
            {"kind": "table", "name": "表A", "query": 0, "pos": [16, 60],
             "size": [600, 300], "cols": ["维度", "度量"]},
            {"kind": "table", "name": "表B", "query": 1, "pos": [16, 60],
             "size": [600, 300], "cols": ["维度", "度量"]},
        ]
        spec["tabs"] = [{"label": "A", "elements": ["表A"]},
                        {"label": "B", "elements": ["表B"]}]
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "multi.jar")
            result = build11.build11_jar(spec, out)
            self.assertEqual(len(result["queries"]), 2)
            check = verify.verify_jar(out)
            self.assertTrue(check["ok"], check["problems"])
            self.assertEqual(len(check.get("live_queries", [])), 2)
            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                self.assertEqual(len([n for n in z.namelist() if n.startswith("Query-16897-")]), 2)
                page = G.parse(z.read([n for n in z.namelist() if n.startswith("Dashboard-")][0]), hints=2)
                elems = G.map_dict(G.get(page, "elems")) or {}
                self.assertIn("表A", elems)
                self.assertIn("表B", elems)
                self.assertIn("页签", elems)


if __name__ == "__main__":
    unittest.main()
