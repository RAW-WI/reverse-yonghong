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
                self.assertEqual(G.get(G.get(table_model, "filter"), "b"), G.S("?{P}"))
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

    def test_parameter_free_component_filters(self):
        spec = _spec()
        spec["data"]["sql"] = "select 'A' as 维度, 1 as 度量, 1 as 编号"
        spec["data"]["columns"].append({"name": "编号", "logical": "int"})
        chart, table, control = spec["elements"][1:]
        chart["filters"] = [
            {"col": "维度", "op": "in", "value": ["A", "B"]},
            {"col": "度量", "op": "gt", "value": 0},
            {"col": "编号", "value": 1},
        ]
        table["filters"] = [{"col": "维度", "value": "A"}]
        control.update(kind="barfilter", filter="filterlist")
        spec["filter_bar"] = True

        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "无参数.jar")
            build11.build11_jar(spec, out)
            check = verify.verify_jar(out)
            self.assertTrue(check["ok"], check["problems"])
            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                query = G.parse(z.read(next(n for n in z.namelist() if n.startswith("Query-16897-"))), hints=2)
                page = G.parse(z.read(next(n for n in z.namelist() if n.startswith("Dashboard-16640-"))), hints=2)
                self.assertEqual(G.get(query, "sql"), G.S(spec["data"]["sql"]))
                self.assertEqual(G.get(query, "params"), G.ARR([]))
                self.assertFalse((G.get(page, "params") or G.ARR([]))[1])
                elems = G.map_dict(G.get(page, "elems"))
                model = G.get(elems["图"], "model")
                tree = G.get(model, "filter")
                self.assertEqual(G.get(G.get(tree, "left"), "b"), G.ARR([G.S("A"), G.S("B")]))
                rest = G.get(tree, "right")
                self.assertEqual(G.get(G.get(rest, "left"), "b"), ("double", 0.0))
                self.assertEqual(G.get(G.get(rest, "right"), "b"), G.L(1))
                filter_map = dict(G.get(model, "filterMap0")[1])
                self.assertEqual(filter_map["_M^V_"], G.ARR([tree]))
                src = G.get(G.get(model, "qinfos")[1][0], "src")
                self.assertEqual(filter_map["_M^K_"], G.ARR([src]))
                self.assertEqual(G.get(G.get(G.get(elems["表"], "model"), "filter"), "b"), G.S("A"))
                fqinfo = G.get(G.get(elems["维度过滤"], "model"), "fqinfo")
                self.assertEqual(G.get(fqinfo, "src"), src)
                self.assertIn("查询", elems)

    def test_invalid_bindings_and_connection_fail_before_output(self):
        cases = []
        spec = _spec()
        spec["data"]["connection"] = "不存在的连接"
        cases.append((spec, "未知连接"))
        spec = _spec()
        spec["data"]["connection"] = "其他环境/新动力"
        cases.append((spec, "未知连接"))
        spec = _spec()
        spec["elements"][1]["y"][0]["col"] = "错误度量"
        cases.append((spec, "没有输出列"))
        spec = _spec()
        spec["elements"][2]["filters"][0]["col"] = "错误过滤列"
        cases.append((spec, "过滤列"))
        for condition, message in (
            ({"param": "P", "value": "A"}, "只能选一个"),
            ({"op": "in", "value": []}, "非空数组"),
            ({"value": "?{P}"}, "参数占位符"),
            ({"value": 1}, "列类型"),
            ({}, "缺少 value 或 param"),
        ):
            spec = _spec()
            spec["elements"][2]["filters"] = [{"col": "维度", **condition}]
            cases.append((spec, message))
        spec = _spec()
        spec["elements"][2]["query"] = 1
        cases.append((spec, "越界"))
        spec = _spec()
        spec["data"]["columns"][1]["logical"] = "numbre"
        cases.append((spec, "未知列类型"))
        with tempfile.TemporaryDirectory() as td:
            for number, (spec, message) in enumerate(cases):
                out = os.path.join(td, f"invalid-{number}.jar")
                with self.subTest(message=message):
                    with self.assertRaisesRegex(ValueError, message):
                        build11.build11_jar(spec, out)
                    self.assertFalse(os.path.exists(out))

    def test_cli_defaults_output_to_yonghong_workspace(self):
        from unittest import mock
        from vdbi import cli
        import contextlib
        import io
        import json
        with tempfile.TemporaryDirectory() as td:
            workspace = os.path.join(td, "yonghong")
            os.mkdir(workspace)
            spec_path = os.path.join(workspace, "spec.json")
            with open(spec_path, "w", encoding="utf-8") as f:
                json.dump(_spec(), f)
            with mock.patch.object(build11, "build11_jar", return_value={}) as builder:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(cli.main(["build11", spec_path]), 0)
            self.assertEqual(builder.call_args.args[1], os.path.join(workspace, "out", _spec()["name"] + ".jar"))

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
