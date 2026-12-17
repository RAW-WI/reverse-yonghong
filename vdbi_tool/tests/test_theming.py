"""Project-level theme config (repo root ``theme.json``)."""
import json
import os
import tempfile
import unittest
import zipfile

from vdbi import build, build11, g5io as G, theming

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


class _Env:
    """Temporarily point VDBI_THEME_CONFIG at a given file."""

    def __init__(self, path):
        self.path = path

    def __enter__(self):
        self.old = os.environ.get(theming.ENV_VAR)
        if self.path is None:
            os.environ.pop(theming.ENV_VAR, None)
        else:
            os.environ[theming.ENV_VAR] = self.path

    def __exit__(self, *exc):
        if self.old is None:
            os.environ.pop(theming.ENV_VAR, None)
        else:
            os.environ[theming.ENV_VAR] = self.old


class ThemeConfigTest(unittest.TestCase):
    def test_repo_theme_json(self):
        cfg = theming.load()
        self.assertIn("local", cfg)
        self.assertIn("factory", cfg)
        loc = theming.local_theme()
        self.assertEqual(loc["themeId"], "SYSTEM_CLASSIC_BLUE")
        self.assertTrue(os.path.isfile(loc["themeFile"]))
        fac = theming.factory_theme()
        self.assertEqual(fac["themePath"], "custom/新动力可视化项目")
        self.assertTrue(os.path.isfile(fac["themeFile"]))
        self.assertGreater(os.path.getsize(fac["themeFile"]), 10000)

    def test_env_override_and_shorthand(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "theme.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"local": "SYSTEM_FOREST_GREEN",
                           "factory": "custom/另一个主题"}, f)
            with _Env(p):
                self.assertEqual(theming.local_theme()["themeId"], "SYSTEM_FOREST_GREEN")
                self.assertEqual(theming.factory_theme()["themePath"], "custom/另一个主题")
                self.assertEqual(theming.factory_theme()["themeFile"], None)

    def test_walk_up_from_subdir(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "theme.json")
            sub = os.path.join(td, "a", "b")
            os.makedirs(sub)
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"local": {"themeId": "SYSTEM_OCEAN_BLUE"}}, f)
            self.assertEqual(theming.config_path(sub), p)
            self.assertEqual(theming.local_theme(sub)["themeId"], "SYSTEM_OCEAN_BLUE")

    def test_missing_config_falls_back(self):
        with _Env(os.path.join(tempfile.gettempdir(), "no-such-theme-config.json")):
            self.assertIsNone(theming.config_path())
            self.assertEqual(theming.local_theme()["themeId"], "SYSTEM_CLASSIC_BLUE")
            self.assertEqual(theming.factory_theme()["themePath"], "")
            self.assertEqual(theming.load(), {})


class LocalThemeApplyTest(unittest.TestCase):
    def _base(self):
        return G.parse(open(os.path.join(build.TPL_DIR, "page_base.bin"), "rb").read())

    def test_apply_local_theme(self):
        page = self._base()
        tid = theming.apply_local_theme(page)
        self.assertEqual(tid, "SYSTEM_CLASSIC_BLUE")
        self.assertEqual(G.val(G.get(page, "themeId")), "SYSTEM_CLASSIC_BLUE")
        ut = G.get(page, "uniqueTheme")
        ref = G.val(G.get(ut, "ref"))
        self.assertEqual(ref["path"], "system/Classic Blue")
        self.assertEqual(ref["assetId"], "SYSTEM_CLASSIC_BLUE")

    def test_explicit_theme_wins(self):
        # build_page only uses theme.json when spec has no explicit theme
        self.assertIn('spec.get("theme")', open(build.__file__, encoding="utf-8").read())

    def test_factory_theme_asset_is_parsable(self):
        raw = open(theming.factory_theme()["themeFile"], "rb").read()
        node = G.parse(raw, hints=2)
        props = G.get(node, "props")
        self.assertEqual(G.val(G.get(props, "id")),
                         "custom_4D9370CF-650C-4D7E-95AB-7D08AD6E530B")
        self.assertEqual(G.val(G.get(node, "name")), "新动力可视化项目")


DONOR = os.path.join(REPO, "报告页面", "工厂已有页面导出", "资源导出", "工艺管理中心.jar")
BIHOME = os.path.join(REPO, "vdbi_tool", "vdbi", "bihome11")


@unittest.skipUnless(os.path.isdir(BIHOME) and os.path.exists(DONOR), "11.0 donor library missing")
class FactoryThemeTest(unittest.TestCase):
    def test_build11_uses_theme_json_theme_file(self):
        from tests.test_build11 import _spec
        with tempfile.TemporaryDirectory() as td:
            cfgpath = os.path.join(td, "theme.json")
            with open(cfgpath, "w", encoding="utf-8") as f:
                json.dump({"factory": {
                    "themePath": "custom/新动力可视化项目",
                    "themeFile": os.path.join(REPO, "themes", "新动力可视化项目.theme"),
                }}, f, ensure_ascii=False)
            out = os.path.join(td, "t.jar")
            with _Env(cfgpath):
                res = build11.build11_jar(_spec(), out)
            self.assertEqual(res["theme"], "custom/新动力可视化项目")
            z = zipfile.ZipFile(out)
            name = [n for n in z.namelist() if n.startswith("Theme-17408-")][0]
            self.assertTrue(name.endswith("custom/新动力可视化项目"))
            self.assertEqual(z.read(name), open(os.path.join(
                REPO, "themes", "新动力可视化项目.theme"), "rb").read())


if __name__ == "__main__":
    unittest.main()
