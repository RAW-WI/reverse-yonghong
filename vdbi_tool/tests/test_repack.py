"""Clone a resource-export page into a live-query template jar."""
import os
import tempfile
import unittest
import zipfile

from vdbi import g5io as G
from vdbi import repack, verify

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SAMPLE = os.path.join(REPO, "报告页面", "工厂已有页面导出", "资源导出", "工艺节拍.jar")


@unittest.skipUnless(os.path.exists(SAMPLE), "factory resource-export sample not present")
class RepackSampleTest(unittest.TestCase):
    def test_clone_single_page(self):
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "工艺节拍-live.jar")
            result = repack.clone_resource_jar(
                SAMPLE, out, name="工艺节拍-克隆测试", output_format="template")
            self.assertTrue(os.path.exists(out))
            check = verify.verify_jar(out)
            self.assertTrue(check["ok"], check["problems"])
            self.assertEqual(check["wire_profile"], "11.0")
            self.assertEqual(len(check.get("live_queries", [])), 4)
            self.assertEqual(result["page"], "工艺节拍-克隆测试")
            self.assertEqual(len(result["queries"]), 4)
            self.assertTrue(result["theme"])
            self.assertEqual(len(result["styles"]), 8)
            self.assertEqual(result["warnings"], [])

            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                names = z.namelist()
                self.assertIn("metaInfo", names)
                dashboard = [n for n in names if n.startswith("Dashboard-")]
                self.assertEqual(len(dashboard), 1)
                self.assertTrue(dashboard[0].endswith("/工艺节拍-克隆测试"))
                self.assertEqual(len([n for n in names if n.startswith("Query-16897-")]), 3)
                self.assertEqual(len([n for n in names if n.startswith("Query-16910-")]), 1)
                self.assertEqual(len([n for n in names if n.startswith("TableStyle-17920-")]), 8)
                self.assertEqual(len([n for n in names if n.startswith("Theme-17408-")]), 1)

                # every binary entry must round-trip
                for n in names:
                    if n.endswith(".png"):
                        continue
                    raw = z.read(n)
                    node = G.parse(raw, hints=2)
                    self.assertEqual(G.serialize(node, hints=2), raw, n)

                meta = G.parse(z.read("metaInfo"), hints=2)
                self.assertEqual(G.val(G.get(meta, "jname")), "工艺节拍-克隆测试")
                self.assertTrue(G.val(G.get(meta, "over")))

                dash = G.parse(z.read(dashboard[0]), hints=2)
                self.assertEqual(G.val(G.get(G.get(dash, "props"), "id")), result["page_id"])

                # renamed clone: every parameter owner points at the new page
                for param in G.get(dash, "params")[1]:
                    owner = G.get(param, "owner")
                    if owner and owner[0] == "assetref":
                        self.assertEqual(owner[1].get("assetId"), result["page_id"])

                # live refs survive: 16897/16910/16640(page owners)/17408(theme)
                refs = repack._walk_refs(dash)
                types = {t for _p, t, _target, _aid, _d in refs}
                self.assertIn(16897, types)
                self.assertIn(16910, types)
                self.assertIn(17408, types)


    def test_clone_resource_bundle(self):
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "工艺节拍-部署.jar")
            result = repack.clone_resource_jar(
                SAMPLE, out, name="工艺节拍-部署测试", output_format="resource")
            self.assertEqual(result["format"], "resource")
            self.assertTrue(result["page_path"].startswith("R2-按项目/"))
            self.assertIn("工艺节拍-部署测试", result["page_path"])
            # single-page source: the whole closure is kept (linked fill page,
            # its Oracle query, both connections)
            self.assertEqual(len(result["queries"]), 5)
            self.assertEqual(len(result["connections"]), 2)
            self.assertTrue(any("新动力" in c for c in result["connections"]))
            self.assertTrue(any("永洪填报" in c for c in result["connections"]))

            check = verify.verify_jar(out)
            self.assertTrue(check["ok"], check["problems"])
            self.assertEqual(check["wire_profile"], "11.0")
            self.assertEqual(check["page_name"], "工艺节拍-部署测试")
            self.assertEqual(len(check.get("pages", [])), 2)
            self.assertEqual(len(check.get("live_queries", [])), 5)

            G.set_version_profile("11.0")
            self.addCleanup(G.set_version_profile, "10.2")
            with zipfile.ZipFile(out) as z:
                names = z.namelist()
                self.assertFalse([n for n in names if n.startswith("template_path/")])
                dashboards = [n for n in names if n.startswith("Dashboard-")]
                self.assertEqual(len(dashboards), 2)
                self.assertTrue(any("工艺节拍-部署测试" in n for n in dashboards))
                self.assertEqual(len([n for n in names if n.startswith("Query-16897-")]), 4)
                self.assertEqual(len([n for n in names if n.startswith("Query-16910-")]), 1)
                self.assertEqual(len([n for n in names if n.startswith("Query-16903-")]), 2)
                self.assertEqual(len([n for n in names if n.startswith("TableStyle-17920-")]), 8)
                self.assertEqual(len([n for n in names if n.startswith("Theme-17408-custom/")]), 1)

                meta = G.parse(z.read("metaInfo"), hints=2)
                self.assertEqual(G.val(G.get(meta, "jname")), "工艺节拍-部署测试")
                self.assertFalse(G.val(G.get(meta, "over")))
                self.assertEqual(G.val(G.get(meta, "ptype")), "z")
                infos = G.get(meta, "infos")[1]
                selected = [i for i in infos if G.val(G.get(i, "selected"))]
                self.assertEqual(len(selected), 1)
                self.assertEqual(G.get(selected[0], "ref")[1].get("assetId"), result["page_id"])
                # resource format keeps the shared theme path
                self.assertIn("custom/新动力可视化项目",
                              [G.get(i, "ref")[1].get("path") for i in infos
                               if G.get(i, "ref") and G.get(i, "ref")[0] == "assetref"])

                for n in names:
                    raw = z.read(n)
                    self.assertEqual(G.serialize(G.parse(raw, hints=2), hints=2), raw, n)


if __name__ == "__main__":
    unittest.main()
