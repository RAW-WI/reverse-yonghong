"""默认资源目录命名 + 冲突避让 + 日期控件 dtype 推断（2026-12-17）。"""
import os
import tempfile
import unittest
from unittest.mock import patch

from vdbi import build, build11, g5io as G, naming

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DONOR = os.path.join(REPO, "报告页面", "工厂已有页面导出", "资源导出", "工艺管理中心.jar")
BIHOME = os.path.join(REPO, "vdbi_tool", "vdbi", "bihome11")


class NamingTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ledger = os.path.join(self._tmp.name, "ledger.json")
        self._orig = naming.LEDGER_PATH
        naming.LEDGER_PATH = self.ledger
        self.addCleanup(setattr, naming, "LEDGER_PATH", self._orig)
        naming._known_cache = None

    def tearDown(self):
        naming._known_cache = None

    def test_default_resource_folder(self):
        f = naming.default_resource_folder(
            {"name": "电压趋势5min", "board": "能源动力", "indicator": "母线电压"},
            today="20261217")
        self.assertEqual(f, "外部导入/本地/能源动力/母线电压_20261217")

    def test_default_folder_fallbacks(self):
        f = naming.default_resource_folder({"name": "某页"}, today="20261217")
        self.assertEqual(f, "外部导入/本地/未分类/某页_20261217")
        # 中文键也接受
        f2 = naming.default_resource_folder(
            {"name": "x", "指标所属板块": "质量", "指标名称": "一次合格率"}, today="20260101")
        self.assertEqual(f2, "外部导入/本地/质量/一次合格率_20260101")

    def test_unique_folder_suffixes_on_conflict(self):
        rs = "R2-按项目/R2_P010 HE三期可视化开发项目"
        known = {rs + "/外部导入/能源/电压_20261217/电压图"}
        f = naming.unique_folder("外部导入/能源/电压_20261217", rs, "电压图", known=known)
        self.assertEqual(f, "外部导入/能源/电压_20261217_2")
        known.add(rs + "/外部导入/能源/电压_20261217_2/电压图")
        f2 = naming.unique_folder("外部导入/能源/电压_20261217", rs, "电压图", known=known)
        self.assertEqual(f2, "外部导入/能源/电压_20261217_3")

    def test_resolve_uses_default_when_empty(self):
        with patch.object(naming, "known_paths", return_value=set()), \
                patch.object(naming, "default_resource_folder", return_value="外部导入/本地/a/b_20261217"):
            folder, path = naming.resolve("", "RS", "页", spec={"name": "页"})
        self.assertEqual(folder, "外部导入/本地/a/b_20261217")
        self.assertEqual(path, "RS/外部导入/本地/a/b_20261217/页")

    def test_record_and_own_paths(self):
        naming.record("RS/a/b", {"name": "b"})
        self.assertIn("RS/a/b", naming.own_paths())
        self.assertIn("RS/a/b", naming.load_ledger())

    def test_known_paths_scans_repo_jars(self):
        naming._known_cache = None
        paths = naming.known_paths()
        # 工厂导出里存在 R2-按项目 的页面
        self.assertTrue(any(p.startswith("R2-按项目/") for p in paths), len(paths))
        self.assertGreater(len(paths), 100)


class DateParamDtypeTest(unittest.TestCase):
    def test_date_column_defaults_to_date_picker(self):
        self.assertEqual(build._resolve_textparam_dtype({"name": "STIME", "col": "检测日期"},
                                                         {"检测日期": "date"}), 13)

    def test_explicit_dtypes(self):
        self.assertEqual(build._resolve_textparam_dtype({"name": "a", "col": "检测日期", "elem_dtype": 12},
                                                         {"检测日期": "date"}), 12)
        self.assertEqual(build._resolve_textparam_dtype({"name": "a", "col": "检测日期", "elem_dtype": 2},
                                                         {"检测日期": "date"}), 2)
        self.assertEqual(build._resolve_textparam_dtype({"name": "a", "col": "检测日期", "finput": 0},
                                                         {"检测日期": "date"}), 2)

    def test_timestamp_and_string_defaults(self):
        self.assertEqual(build._resolve_textparam_dtype({"name": "a", "col": "c"}, {"c": "timestamp"}), 12)
        self.assertEqual(build._resolve_textparam_dtype({"name": "a", "col": "c"}, {"c": "string"}), 12)

    def test_date_picker_with_finput_zero_is_rejected(self):
        with self.assertRaises(ValueError):
            build._resolve_textparam_dtype(
                {"name": "STIME", "col": "检测日期", "elem_dtype": 13, "finput": 0},
                {"检测日期": "date"})


@unittest.skipUnless(os.path.isdir(BIHOME) and os.path.exists(DONOR), "11.0 donor library missing")
class Build11NamingTest(unittest.TestCase):
    def _spec(self):
        from tests.test_build11 import _spec
        spec = _spec()
        spec.pop("resource_folder", None)  # 走默认命名
        spec["board"] = "能源动力"
        spec["indicator"] = "母线电压"
        return spec

    def test_default_folder_and_no_collision(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.object(naming, "LEDGER_PATH", os.path.join(td, "ledger.json")):
                naming._known_cache = None
                try:
                    out = os.path.join(td, "a.jar")
                    res = build11.build11_jar(self._spec(), out)
                    self.assertIn("/外部导入/工厂/能源动力/母线电压_", res["page_path"])
                    self.assertTrue(res["page_path"].endswith("/11页测试"))
                    self.assertEqual(res["resource_folder"].split("/")[0], "外部导入")
                    # 重生成同一 spec：允许复用同一路径
                    res2 = build11.build11_jar(self._spec(), os.path.join(td, "b.jar"))
                    self.assertEqual(res["page_path"], res2["page_path"])
                    # 外部（别的工具/导出）已占用同路径 → 自动后缀
                    with patch.object(naming, "known_paths", return_value={res["page_path"]}):
                        naming._known_cache = None
                        res3 = build11.build11_jar(self._spec(), os.path.join(td, "c.jar"))
                    self.assertNotEqual(res3["page_path"], res["page_path"])
                    self.assertTrue(res3["page_path"].rstrip("/").split("/")[-2].endswith("_2"))
                finally:
                    naming._known_cache = None

    def test_dateparam_kind_produces_date_picker(self):
        with tempfile.TemporaryDirectory() as td:
            spec = self._spec()
            spec["elements"] = list(spec["elements"]) + [
                {"kind": "dateparam", "name": "DAY", "label": "日期", "value": "", "col": "检测日期",
                 "pos": [740, 130], "size": [200, 34]}
            ]
            spec["data"]["columns"].append({"name": "检测日期", "logical": "date"})
            spec["data"]["sql"] = "select 'A' as 维度, 1 as 度量, date('2026-12-17') as 检测日期"
            with patch.object(naming, "LEDGER_PATH", os.path.join(td, "ledger.json")):
                naming._known_cache = None
                try:
                    res = build11.build11_jar(spec, os.path.join(td, "d.jar"))
                finally:
                    naming._known_cache = None
            self.assertIn("DAY", res["elements"])
            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            import zipfile
            with zipfile.ZipFile(res["out"]) as z:
                dash = [n for n in z.namelist() if n.startswith("Dashboard-16640-")][0]
                page = G.parse(z.read(dash))
                elems = G.map_dict(G.get(page, "elems"))
                node = elems["DAY"]
                model = G.get(node, "model")
                self.assertEqual(G.val(G.get(model, "dtype")), 13)
                self.assertEqual(G.val(G.get(G.get(model, "fInput"), "type")), 13)


class EnvironmentRuleTest(unittest.TestCase):
    """固定规则：环境目录 外部导入/<本地|工厂>/<板块>/<指标>_<yyyymmdd>。"""

    def test_default_env_by_profile(self):
        spec = {"name": "电压", "board": "能源动力", "indicator": "母线电压"}
        self.assertEqual(
            naming.default_resource_folder(spec, today="20261217", profile="10"),
            "外部导入/本地/能源动力/母线电压_20261217")
        self.assertEqual(
            naming.default_resource_folder(spec, today="20261217", profile="11"),
            "外部导入/工厂/能源动力/母线电压_20261217")

    def test_spec_env_explicit_and_conflict(self):
        self.assertEqual(naming.environment({"env": "factory"}, "11"), "工厂")
        self.assertEqual(naming.environment({"env": "local"}, "10"), "本地")
        with self.assertRaises(ValueError):
            naming.environment({"env": "本地"}, "11")
        with self.assertRaises(ValueError):
            naming.normalize_env("火星")

    def test_legacy_folder_gets_env_layer(self):
        self.assertEqual(naming.env_prefix("外部导入/能源动力/母线电压_20261217", "本地"),
                         "外部导入/本地/能源动力/母线电压_20261217")
        self.assertEqual(naming.env_prefix("外部导入/工厂/能源动力/母线电压_20261217", "工厂"),
                         "外部导入/工厂/能源动力/母线电压_20261217")

    def test_wrong_env_or_foreign_folder_rejected(self):
        with self.assertRaises(ValueError):
            naming.env_prefix("外部导入/工厂/能源动力/母线电压_20261217", "本地")
        with self.assertRaises(ValueError):
            naming.env_prefix("其他目录/能源动力/母线电压_20261217", "本地")

    def test_resolve_applies_profile(self):
        with patch.object(naming, "known_paths", return_value=set()):
            folder, path = naming.resolve(
                "", "RS", "页",
                spec={"name": "页", "board": "质量", "indicator": "合格率"}, profile="11")
        self.assertTrue(folder.startswith("外部导入/工厂/质量/合格率_"), folder)
        self.assertEqual(path, "RS/" + folder + "/页")

    def test_10_2_page_id_has_local_env_prefix(self):
        pid = build.page_id_for("电压趋势")
        self.assertTrue(pid.startswith("本地_电压趋势_"), pid)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(os.path.isdir(BIHOME) and os.path.exists(DONOR), "11.0 donor library missing")
class RebuildCommandTest(unittest.TestCase):
    def test_rebuild_11_one_command(self):
        import contextlib, io, json
        from vdbi import cli

        with tempfile.TemporaryDirectory() as td:
            spec = Build11NamingTest._spec(None)
            p = os.path.join(td, "spec.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(spec, f, ensure_ascii=False)
            out = os.path.join(td, "out.jar")
            with patch.object(naming, "LEDGER_PATH", os.path.join(td, "ledger.json")):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = cli.main(["rebuild", p, "-o", out])
            self.assertEqual(rc, 0)
            rep = json.loads(buf.getvalue())
            self.assertTrue(rep["ok"])
            self.assertIn("timings_s", rep)
            self.assertIn("verify", rep)
            self.assertTrue(rep["verify"]["ok"])
            self.assertTrue(os.path.exists(out))
