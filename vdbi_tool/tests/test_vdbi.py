"""端到端自测：格式往返、真实资产复现、生成物结构校验。

运行： python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from pathlib import Path  # noqa: E402

from vdbi import build, g5io as G, inspect as insp, verify  # noqa: E402

BIHOME = build.DEFAULT_BIHOME
SAMPLE_JAR = "/Users/yingwi/Documents/vividime/报告页面/发动机节拍详细数据.jar"
DEMO_DB = os.path.join(BIHOME, "dashboard", "__typical_function_demonstration_file__",
                       "__chart_file__.db")
SAMPLE_CONN = os.path.join(BIHOME, "query", "___CONNECTION___", "vividime",
                           "dataphin湖仓结果数据.conn")


def _find_leaf(folder, suffix):
    """Depth-first search for a leaf whose name ends with *suffix*."""
    for key, value in (G.map_dict(G.get(folder, "children")) or {}).items():
        if key.endswith(suffix):
            return value
        found = _find_leaf(value, suffix)
        if found is not None:
            return found
    return None


def _spec():
    return {
        "name": "自测看板",
        "size": [900, 600],
        "user": "admin",
        "data": {
            "name": "自测查询",
            "columns": [
                {"name": "line", "label": "产线", "type": "string", "dim": True},
                {"name": "takt", "label": "节拍", "type": "number", "dim": False},
            ],
            "rows": [["A", 41.5], ["B", 52.0], ["C", 47.25]],
        },
        "elements": [
            {"kind": "text", "name": "标题", "pos": [40, 20], "size": [400, 40], "text": "自测"},
            {"kind": "chart", "chart": "bar", "name": "柱", "pos": [40, 80], "size": [400, 260],
             "x": ["line"], "y": [{"col": "takt", "agg": "avg", "label": "平均节拍"}]},
            {"kind": "table", "name": "表", "pos": [460, 80], "size": [400, 260],
             "cols": ["line", "takt"]},
        ],
    }


class RoundTripTest(unittest.TestCase):
    """我们的读写器必须与产品逐字节一致。"""

    def test_sample_page_roundtrip(self):
        with zipfile.ZipFile(SAMPLE_JAR) as zf:
            page = [n for n in zf.namelist() if n.startswith("Dashboard-")][0]
            raw = zf.read(page)
            meta = zf.read("metaInfo")
        self.assertEqual(G.serialize(G.parse(raw)), raw)
        self.assertEqual(G.serialize(G.parse(meta)), meta)

    def test_parse_detects_11_profile(self):
        """11.0 pages (ver first, AssetRef 681 + 2-byte trailer) auto-detect."""
        G.set_version_profile("11.0")
        try:
            page = G.INFO(199, [
                ("ver", G.S("11.0")),
                ("src", G.ASSETREF(16902, "Dashboard/__template__/q")),
            ])
            raw = G.serialize(page)
        finally:
            G.set_version_profile("10.2")
        node, wire = G.parse_ex(raw)
        self.assertEqual(wire.ver, "11.0")
        ref = G.get(node, "src")
        self.assertEqual(ref[1]["tail"], b"\x00\x01")
        # writer emits the 681 layout for nodes that carry the trailer, so a
        # round trip under the default 10.2 profile is still byte-exact.
        self.assertEqual(G.serialize(node), raw)

    def test_real_assets_reencode(self):
        for path in (DEMO_DB, SAMPLE_CONN):
            raw = open(path, "rb").read()
            self.assertEqual(G.encode_db(G.decode_db(raw)), raw, path)


class JarRewriteTest(unittest.TestCase):

    def test_sample_jar_rewrites_identically(self):
        import subprocess as sp
        tmp = tempfile.mkdtemp(prefix="vdbi-rw-")
        try:
            dst = os.path.join(tmp, "rewritten.jar")
            out = sp.run([sys.executable, "-m", "vdbi.cli", "rewrite", SAMPLE_JAR, dst],
                         cwd=HERE, capture_output=True, text=True, check=True)
            self.assertIn('"identical": true', out.stdout)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class BuildTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="vdbi-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_and_verify(self):
        out = os.path.join(self.tmp, "out.jar")
        build.build_jar(_spec(), out)
        result = verify.verify_jar(out)
        self.assertTrue(result["ok"], result["problems"])
        self.assertEqual(result["page_class"], "g5.db.Dashboard")
        self.assertEqual(len(result["elements"]), 3)
        self.assertTrue(result["page_roundtrip"])
        self.assertTrue(result["meta_roundtrip"])

    def test_chart_types(self):
        for name, mtype in (("bar", 1), ("stack_bar", 513), ("line", 2), ("pie", 528)):
            spec = _spec()
            spec["elements"] = [{"kind": "chart", "chart": name, "name": "图",
                                 "pos": [0, 0], "size": [400, 300],
                                 "x": ["line"], "y": [{"col": "takt", "agg": "sum"}]}]
            out = os.path.join(self.tmp, "%s.jar" % name)
            build.build_jar(spec, out)
            page = build.page_bytes(out) if hasattr(build, "page_bytes") else None
            with zipfile.ZipFile(out) as zf:
                entry = [n for n in zf.namelist() if n.startswith("Dashboard-")][0]
                page = G.parse(zf.read(entry))
            elem = G.map_dict(G.get(page, "elems"))["图"]
            model = G.get(elem, "model")
            qi = G.get(model, "qinfos")[1][0]
            self.assertEqual(G.val(G.get(qi, "mtype")), mtype, name)

    def test_snapshot_matches_input(self):
        spec = _spec()
        out = os.path.join(self.tmp, "snap.jar")
        build.build_jar(spec, out)
        with zipfile.ZipFile(out) as zf:
            entry = [n for n in zf.namelist() if n.startswith("Dashboard-")][0]
            page = G.parse(zf.read(entry))
        leaf = _find_leaf(G.get(page, "qryRoot"), ".eqry")
        self.assertIsNotNone(leaf, "内嵌查询快照缺失")
        data = G.decode_db(G.to_bytes(G.get(leaf, "data")))
        fields = dict(data)
        rows_len = G.val(fields["gridLen"])
        self.assertEqual(rows_len, 4)              # 3 行 + 表头
        series = fields["G5_COL_takt"]
        self.assertEqual(series[0], "arr")
        self.assertEqual([node[1] for node in series[1]], [41.5, 52.0, 47.25])


@unittest.skipUnless(shutil.which("docker"), "docker 不可用")
class MysqlTest(unittest.TestCase):

    def test_query_and_build(self):
        header, rows = build.mysql_query(
            "select production_line, count(*) as cnt from engine_machining_takt "
            "group by production_line limit 3")
        self.assertEqual(header, ["production_line", "cnt"])
        self.assertGreater(len(rows), 0)
        spec = {
            "name": "SQL 看板", "size": [800, 500],
            "data": {"name": "产线工单数",
                     "sql": "select production_line, count(*) as cnt from engine_machining_takt "
                            "group by production_line"},
            "elements": [{"kind": "chart", "chart": "bar", "name": "图", "pos": [20, 20],
                          "size": [600, 300], "x": ["production_line"],
                          "y": [{"col": "cnt", "agg": "sum"}]}],
        }
        tmp = tempfile.mkdtemp(prefix="vdbi-sql-")
        try:
            out = os.path.join(tmp, "sql.jar")
            result = build.build_jar(spec, out)
            self.assertGreater(result["rows"], 0)
            self.assertTrue(verify.verify_jar(out)["ok"])
            if os.path.exists("/Applications/vividimeBI/vividime/product/product.jar"):
                check = subprocess.run(
                    [os.path.join(HERE, "scripts", "java_check.sh"), out],
                    capture_output=True, text=True)
                self.assertIn("unread=0", check.stdout + check.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()


class VersionProfileTest(unittest.TestCase):
    """The factory environment runs 11.0; its jars must round-trip byte-identically."""

    JAR = Path(__file__).resolve().parents[2] / "报告页面/工厂已有页面导出/焊接.jar"

    def setUp(self):
        G.set_version_profile("10.2")
        self.addCleanup(G.set_version_profile, "10.2")

    def test_factory_jar_roundtrip(self):
        if not self.JAR.exists():
            self.skipTest("factory sample not available")
        G.set_version_profile("11.0")
        with zipfile.ZipFile(self.JAR) as zf:
            for name in zf.namelist():
                if name.startswith("template_path/"):
                    continue
                body = zf.read(name)
                node = G.parse(body)
                self.assertEqual(G.serialize(node), body, name)

    def test_factory_version_detected(self):
        if not self.JAR.exists():
            self.skipTest("factory sample not available")
        text = insp.describe(str(self.JAR))
        self.assertIn("wire profile: 11.0", text)
        self.assertIn("g5.db.Dashboard", text)


class LiveModeTest(unittest.TestCase):
    """Live pages reference a server-side query asset instead of a snapshot."""

    SPEC = {
        "name": "实时测试页",
        "size": [900, 600],
        "user": "admin",
        "data": {
            "mode": "live",
            "name": "实时查询",
            "folder": "AI实时查询",
            "connection": "___CONNECTION___/vividime/dataphin湖仓结果数据",
            "connectionId": "3113cc87-00f7-4334-9ec3-cb6e70252ec1",
            "sql": "select production_line, cycle_time_s from vividime.engine_machining_takt",
            "columns": [
                {"name": "production_line", "type": "string"},
                {"name": "cycle_time_s", "type": "number"},
            ],
        },
        "elements": [
            {"kind": "chart", "chart": "bar", "name": "柱", "pos": [10, 10], "size": [400, 260],
             "x": ["production_line"], "y": [{"col": "cycle_time_s", "agg": "avg"}]},
        ],
    }

    def test_build_live_jar(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        out = os.path.join(tmp, "live.jar")
        info = build.build_jar(dict(self.SPEC), out)
        self.assertEqual(info["rows"], 0)

        rep = verify.verify_jar(out)
        self.assertTrue(rep["ok"], rep["problems"])
        self.assertIn("Query-16897-AI实时查询/实时查询", rep["bundled_assets"])
        self.assertEqual({r[1] for r in rep["refs"] if r[1] != 17408}, {16897})
        self.assertNotIn("/Dashboard/__template__/实时查询.eqry", [l[0] for l in rep["qry_leaves"]])

    def test_query_payload_roundtrip(self):
        from vdbi import query as Q

        entries = Q.sql_query_entries("select 1", [{"name": "c", "type": "int"}],
                                      "___CONNECTION___/x", "abc")
        data = Q.encode_query_file(entries)
        import zlib as _zlib
        back = G.parse_data(_zlib.decompress(data))
        node = G.INFO(0, back)
        self.assertEqual(G.val(G.get(node, "sql")), "select 1")
        self.assertEqual(G.get(node, "ref")[1]["path"], "___CONNECTION___/x")
