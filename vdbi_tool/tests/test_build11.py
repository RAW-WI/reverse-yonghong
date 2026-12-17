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
        "resource_folder": "外部导入/工厂/测试/11页测试_20261217",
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
            self.assertEqual(len(result["connections"]), 1)
            self.assertIn("新动力", result["connections"][0])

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
                self.assertEqual(len([n for n in names if n.startswith("Query-16903-")]), 1)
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
                # the measure must not keep the donor page's display columns:
                # they are emitted around the query's SUB_QRY and would fail
                # with "Unknown column 'pass_rate' in 'table list'".
                chart_qi = G.get(G.get(elems["图"], "model"), "qinfos")[1][0]
                chart_y = G.get(chart_qi, "ycols")[1][0]
                self.assertEqual(G.get(G.get(chart_y, "text"), "cols")[1], [])
                self.assertEqual(
                    [k[1] for k in G.get(G.get(chart_y, "topt"), "keys")[1]],
                    ["Sum_度量"])
                total_opt = G.get(G.get(chart_y, "mopt"), "totalOpt")
                total_keys = G.get(total_opt, "keys") if total_opt is not None else None
                self.assertTrue(total_keys is None or total_keys[1] == [])
                self.assertNotIn(b"pass_rate", z.read(dash[0]))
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

    def test_compact_detail_titles_cascade_and_color(self):
        spec = _spec()
        spec["name"] = "11页紧凑详情测试"
        spec["data"]["name"] = "紧凑详情查询"
        spec["data"]["sql"] = "select 'A' as 工序号, 'B' as 机型号, 1 as 超差量"
        spec["data"]["columns"] = [
            {"name": "工序号", "type": "string"},
            {"name": "机型号", "type": "string"},
            {"name": "超差量", "type": "number"},
        ]
        spec["elements"] = [
            {"kind": "list", "name": "工序下拉", "query": 0, "col": "工序号",
             "multi": True, "select_all": True, "page_param": False,
             "pos": [10, 15]},
            {"kind": "list", "name": "机型下拉", "query": 0, "col": "机型号",
             "multi": True, "select_all": True, "page_param": False,
             "filters": [{"col": "工序号", "op": "in", "param": "工序下拉"}],
             "pos": [260, 15]},
            {"kind": "table", "name": "明细表", "query": 0,
             "title": "缸体（FD01） · 超差明细", "paged": True, "col_width": 130,
             "pos": [10, 60], "size": [600, 300], "cols": ["工序号", "机型号", "超差量"]},
            {"kind": "chart", "chart": "bar", "name": "TOP图", "query": 0,
             "title": "缸体 超差量 TOP20", "x": ["机型号"],
             "y": [{"col": "超差量", "color": "#357ABD"}],
             "pos": [10, 380], "size": [600, 300]},
        ]
        spec["commit"] = {"name": "查询", "label": "查 询"}
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "compact.jar")
            build11.build11_jar(spec, out)
            self.assertTrue(verify.verify_jar(out)["ok"])

            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                page = G.parse(z.read(
                    [n for n in z.namelist() if n.startswith("Dashboard-")][0]), hints=2)
                elems = G.map_dict(G.get(page, "elems")) or {}

                list_model = G.get(elems["工序下拉"], "model")
                list_size = G.to_py(G.get(list_model, "size"))
                self.assertEqual((list_size["width"], list_size["height"]), (240, 36))
                commit_model = G.get(elems["查询"], "model")
                commit_size = G.to_py(G.get(commit_model, "size"))
                self.assertEqual((commit_size["width"], commit_size["height"]), (100, 36))
                self.assertEqual(G.to_py(G.get(commit_model, "pos")), {"x": 516, "y": 15})

                table = G.get(elems["明细表"], "model")
                self.assertTrue(G.to_py(G.get(table, "showTitle")))
                self.assertTrue(G.to_py(G.get(table, "paged")))
                self.assertEqual(G.to_py(G.get(table, "colAutoWidth")), 130)
                self.assertTrue(G.to_py(G.get(G.get(table, "rtqinfo"), "aggregate")))
                fmts = G.get(G.get(table, "fmts"), "dFormatArray")[1]
                self.assertEqual([G.to_py(G.get(f, "alignAndWrap")) for f in fmts], [5, 5, 5, 5])

                cascade = G.get(G.get(elems["机型下拉"], "model"), "filter")
                self.assertIsNotNone(cascade)
                self.assertEqual(G.to_py(G.get(cascade, "op")), 9)
                self.assertEqual(G.to_py(G.get(cascade, "b")), ["?{工序下拉}"])
                self.assertIsNone(G.get(G.get(elems["机型下拉"], "model"), "filterMap0"))

                chart = G.get(elems["TOP图"], "model")
                xtitle = G.get(G.get(chart, "cinfo"), "xtitle")
                self.assertTrue(G.to_py(G.get(xtitle, "visible")))
                self.assertEqual(G.to_py(G.get(xtitle, "rttitle")), "机型号/超差量")
                legends = G.get(G.get(chart, "cinfo"), "legends")
                self.assertIsNone(G.get(legends, "title"))
                y = G.get(G.get(chart, "qinfos")[1][0], "ycols")[1][0]
                cpattern = G.get(G.get(G.get(y, "color"), "color"), "cpattern")
                self.assertEqual(G.to_py(G.get(cpattern, "color")), -13272387)

    def test_date_param_is_date_picker_and_filter_uses_date_type(self):
        spec = _spec()
        spec["name"] = "11页日期控件测试"
        spec["data"]["name"] = "日期控件查询"
        spec["data"]["sql"] = "select cast('2026-01-01' as date) as 检测日期, 1 as 度量"
        spec["data"]["columns"] = [
            {"name": "检测日期", "type": "date"},
            {"name": "度量", "type": "number"},
        ]
        spec["elements"] = [
            {"kind": "textparam", "name": "STIME", "label": "起始日期",
             "value": "2025-01-01", "elem_dtype": 13, "page_param": False,
             "pos": [16, 10], "size": [180, 34]},
            {"kind": "table", "name": "表", "pos": [16, 60], "size": [600, 300],
             "cols": ["检测日期", "度量"],
             "filters": [{"col": "检测日期", "op": "ge", "param": "STIME"}]},
        ]
        spec["commit"] = {"name": "查询", "label": "查 询",
                          "pos": [220, 10], "size": [88, 34]}
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "date-param.jar")
            build11.build11_jar(spec, out)
            self.assertTrue(verify.verify_jar(out)["ok"])

            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                page = G.parse(z.read(
                    [n for n in z.namelist() if n.startswith("Dashboard-")][0]), hints=2)
                self.assertNotIn(
                    "STIME",
                    [G.to_py(G.get(p, "name")) for p in G.get(page, "params")[1]])
                elems = G.map_dict(G.get(page, "elems")) or {}
                self.assertIn("查询", elems)
                date_elem = elems["STIME"]
                self.assertEqual(G.cname(date_elem[1]), "g5.db.elem.TextParamElem")
                model = G.get(date_elem, "model")
                self.assertEqual(G.to_py(G.get(model, "dtype")), 13)
                f_input = G.get(model, "fInput")
                self.assertEqual(G.cname(f_input[1]), "g5.db.form.DateInput")
                self.assertEqual(G.to_py(G.get(f_input, "type")), 13)
                self.assertIsNotNone(G.get(model, "def1"))

                table_model = G.get(elems["表"], "model")
                cond = G.get(table_model, "filter")
                self.assertEqual(G.to_py(G.get(cond, "type")), 13)
                a = G.get(cond, "a")
                self.assertEqual(G.to_py(G.get(a, "dtype")), 13)
                self.assertEqual(G.to_py(G.get(a, "db_type")), 91)
                self.assertEqual(G.to_py(G.get(cond, "b")), "?{STIME}")

                query = G.parse(z.read(
                    [n for n in z.namelist() if n.startswith("Query-16897-")][0]), hints=2)
                bcols = {G.to_py(G.get(c, "name")): c for c in G.get(query, "bcols")[1]}
                self.assertEqual(G.to_py(G.get(bcols["检测日期"], "dtype")), 13)
                self.assertEqual(G.to_py(G.get(bcols["检测日期"], "db_type")), 91)

    def test_multi_list_param_publishes_multi_and_clears_donor(self):
        spec = _spec()
        spec["name"] = "11页多选参数测试"
        spec["data"]["name"] = "多选参数查询"
        spec["data"]["sql"] = (
            "select 'A' as 维度, 1 as 度量 from dual where 1=1 "
            "<P> and 'A' in ?{P} </P>")
        spec["data"]["params"] = [{"name": "P", "dtype": 2, "multi": True}]
        spec["elements"] = [
            {"kind": "list", "name": "维度参数", "col": "维度", "param": "P",
             "label": "维度", "multi": True, "show_select_all": True,
             "pos": [16, 10], "size": [240, 34]},
            {"kind": "combo", "name": "维度下拉", "col": "维度", "param": "Q",
             "label": "维度下拉", "pos": [16, 54], "size": [240, 34]},
            {"kind": "table", "name": "表", "pos": [16, 100],
             "size": [600, 300], "cols": ["维度", "度量"]},
        ]
        spec["commit"] = {"name": "查询", "label": "查 询",
                          "pos": [280, 10], "size": [88, 34]}
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "multi-param.jar")
            build11.build11_jar(spec, out)
            self.assertTrue(verify.verify_jar(out)["ok"])

            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                query = G.parse(z.read(
                    [n for n in z.namelist() if n.startswith("Query-16897-")][0]), hints=2)
                params = (G.get(query, "params") or ("arr", []))[1]
                self.assertEqual(len(params), 1)
                self.assertTrue(G.to_py(G.get(params[0], "multi")))
                self.assertEqual(G.to_py(G.get(params[0], "values")), [])

                page = G.parse(z.read(
                    [n for n in z.namelist() if n.startswith("Dashboard-")][0]), hints=2)
                by_name = {G.to_py(G.get(p, "name")): p
                           for p in G.get(page, "params")[1]}
                self.assertTrue(G.to_py(G.get(by_name["P"], "multi")))

                elems = G.map_dict(G.get(page, "elems")) or {}
                list_elem = elems["维度参数"]
                self.assertEqual(G.cname(list_elem[1]), "g5.db.elem.ListParamElem")
                list_model = G.get(list_elem, "model")
                self.assertEqual(G.to_py(G.get(list_model, "title")), "维度")
                attrs = G.get(list_model, "attrs")
                self.assertFalse(G.to_py(G.get(attrs, "single")))
                self.assertTrue(G.to_py(G.get(attrs, "isShowSelectAll")))
                self.assertFalse(G.to_py(G.get(attrs, "isSelectAll")))
                self.assertEqual(G.to_py(G.get(list_model, "selectList"))["vals"], [])
                holder = G.get(list_model, "pqinfo")
                self.assertIsNotNone(G.get(holder, "label"))

                combo_model = G.get(elems["维度下拉"], "model")
                self.assertIsNone(G.get(combo_model, "filter"))
                self.assertIsNone(G.get(combo_model, "filterMap0"))

    def test_filter_control_can_share_chart_dataset(self):
        spec = _spec()
        spec["name"] = "11页共享数据集筛选测试"
        spec["data"]["name"] = "共享数据集查询"
        spec["data"]["sql"] = "select 'A' as 维度, 1 as 度量 from dual"
        spec["elements"] = [
            {"kind": "list", "name": "维度参数", "col": "维度", "query": 0,
             "label": "维度", "multi": True, "show_select_all": True,
             "page_param": False, "pos": [16, 10], "size": [240, 34]},
            {"kind": "table", "name": "表", "pos": [16, 60],
             "size": [600, 300], "cols": ["维度", "度量"],
             "filters": [
                 {"col": "维度", "op": "in", "param": "维度参数"},
             ]},
        ]
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "shared-dataset.jar")
            build11.build11_jar(spec, out)
            self.assertTrue(verify.verify_jar(out)["ok"])

            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                page = G.parse(z.read(
                    [n for n in z.namelist() if n.startswith("Dashboard-")][0]), hints=2)
                self.assertEqual(
                    [G.to_py(G.get(p, "name"))
                     for p in (G.get(page, "params") or ("arr", []))[1]], [])
                elems = G.map_dict(G.get(page, "elems")) or {}
                control = G.get(elems["维度参数"], "model")
                self.assertEqual(G.cname(elems["维度参数"][1]), "g5.db.elem.ListParamElem")
                self.assertEqual(G.to_py(G.get(control, "name")), "维度参数")
                table = G.get(elems["表"], "model")
                tree = G.get(table, "filter")
                self.assertIsNotNone(tree)

                def conditions(node):
                    if not node:
                        return []
                    if node[0] == "info" and node[1] == 23:
                        return [node]
                    if node[0] == "info":
                        out = []
                        for _key, value in node[2]:
                            out.extend(conditions(value))
                        return out
                    return []

                conds = conditions(tree)
                self.assertEqual(len(conds), 1)
                self.assertEqual(G.to_py(G.get(conds[0], "op")), 9)
                self.assertEqual(G.to_py(G.get(conds[0], "b")), ["?{维度参数}"])
                # control's candidate query == table's query asset
                pq = G.get(control, "pqinfo")
                tq = G.get(G.get(table, "qinfos")[1][0], "src")
                self.assertEqual(G.to_py(G.get(pq, "src")), G.to_py(tq))

    def test_each_chart_measure_keeps_its_own_options(self):
        """Measures must not share the cached donor mopt (tooltip/total leak)."""
        spec = _spec()
        spec["name"] = "11页多图提示测试"
        spec["data"]["name"] = "多图提示查询"
        spec["data"]["sql"] = "select 'A' as 维度, 1 as 度量, 2 as 度量二"
        spec["data"]["columns"] = [
            {"name": "维度", "logical": "string"},
            {"name": "度量", "logical": "number"},
            {"name": "度量二", "logical": "number"},
        ]
        spec["elements"] = [
            {"kind": "chart", "chart": "line", "name": "图一", "pos": [16, 50],
             "size": [700, 300], "x": ["维度"],
             "y": [{"col": "度量", "agg": "max"}]},
            {"kind": "chart", "chart": "line", "name": "图二", "pos": [16, 360],
             "size": [700, 300], "x": ["维度"],
             "y": [{"col": "度量二", "agg": "max"}]},
        ]
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "chart-options.jar")
            build11.build11_jar(spec, out)
            self.assertTrue(verify.verify_jar(out)["ok"])

            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                page = G.parse(z.read(
                    [n for n in z.namelist() if n.startswith("Dashboard-")][0]), hints=2)
                elems = G.map_dict(G.get(page, "elems")) or {}

                def first_measure(name):
                    qi = G.get(G.get(elems[name], "model"), "qinfos")[1][0]
                    y = G.get(qi, "ycols")[1][0]
                    return y, G.get(y, "mopt")

                for name, column in (("图一", "度量"), ("图二", "度量二")):
                    y, mopt = first_measure(name)
                    tip = G.to_py(G.get(mopt, "defTipFormat"))
                    self.assertIn("%s:{col['%s']}" % (column, column), tip)
                    keys = [k[1] for k in G.get(G.get(y, "topt"), "keys")[1]]
                    self.assertEqual(keys, ["Max_" + column])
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
        spec = _spec()
        spec["elements"].append({"kind": "combo", "name": "单选误配多选",
                                 "col": "维度", "param": "P", "multi": True,
                                 "pos": [740, 130], "size": [200, 34]})
        cases.append((spec, "combo 是单选"))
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

    def test_button_wraps_below_last_filter(self):
        spec = _spec()
        spec["name"] = "11页按钮换行测试"
        spec["size"] = [1000, 600]
        spec["data"]["name"] = "按钮换行查询"
        spec["data"]["sql"] = "select 'A' as 工序号, 1 as 度量"
        spec["data"]["columns"] = [
            {"name": "工序号", "type": "string"},
            {"name": "度量", "type": "number"},
        ]
        spec["elements"] = [
            {"kind": "list", "name": "工序下拉", "query": 0, "col": "工序号",
             "multi": True, "page_param": False, "pos": [700, 15]},
            {"kind": "table", "name": "表", "pos": [10, 80],
             "size": [600, 300], "cols": ["工序号", "度量"]},
        ]
        spec["commit"] = {"name": "查询", "label": "查 询"}
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "wrap.jar")
            build11.build11_jar(spec, out)
            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                page = G.parse(z.read(
                    [n for n in z.namelist() if n.startswith("Dashboard-")][0]), hints=2)
                elems = G.map_dict(G.get(page, "elems")) or {}
                commit = G.get(elems["查询"], "model")
                self.assertEqual(G.to_py(G.get(commit, "pos")), {"x": 700, "y": 59})
                size = G.to_py(G.get(commit, "size"))
                self.assertEqual((size["width"], size["height"]), (100, 36))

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
                tab_model = G.get(elems["页签"], "model")
                self.assertEqual(G.to_py(G.get(tab_model, "dir")), 0)
                self.assertEqual(G.to_py(G.get(tab_model, "tabStyle")), 0)
                self.assertEqual(G.to_py(G.get(tab_model, "left")), 0)
                self.assertEqual(G.to_py(G.get(tab_model, "top")), 0)


if __name__ == "__main__":
    unittest.main()
