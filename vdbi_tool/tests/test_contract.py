"""Regression coverage for the spec dialect used by the skill and its examples."""
import copy
import importlib.util
import io
import json
import tempfile
import sys
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vdbi import build, cli, g5io as G, verify

DATA = {"mode": "live", "name": "产量查询", "connection": "___CONNECTION___/本机",
        "sql": "select t.qty as 产量 from ads.metrics t",
        "columns": [{"name": "产量", "logical": "number"}]}
SPEC = {"name": "产量", "data": DATA,
        "elements": [{"name": "明细", "kind": "table", "columns": [{"col": "产量"}]}]}
DDL = "CREATE TABLE ads.metrics (qty DECIMAL(12,2), line VARCHAR(20))"


class BindingTest(unittest.TestCase):
    def test_single_and_multi_query_binaries(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work, "out.jar")
            for multi in (False, True):
                spec = copy.deepcopy(SPEC)
                if multi:
                    spec["data"] = {"mode": "live", "connection": DATA["connection"], "queries": [DATA]}
                build.build_jar(spec, str(path))
                with zipfile.ZipFile(path) as jar:
                    page = G.parse(jar.read(next(n for n in jar.namelist() if n.startswith("Dashboard-"))))
                    query = G.parse(jar.read("Query-16897-产量/产量查询"), hints=130)
                col = G.get(query, "bcols")[1][0]
                self.assertEqual(G.val(G.get(col, "dtype")), 10)
                model = G.get(G.map_dict(G.get(page, "elems"))["明细"], "model")
                for qi in [G.get(model, "qinfos")[1][0], G.get(model, "rtqinfo")]:
                    if qi is not None:
                        bound = G.get(qi, "cols")[1]
                        self.assertEqual([G.val(G.get(G.get(c, "col"), "name")) for c in bound], ["产量"])

    def test_build_refuses_wrong_query_field(self):
        spec = copy.deepcopy(SPEC)
        spec["elements"][0]["columns"] = [{"name": "qty"}]
        with tempfile.TemporaryDirectory() as work, self.assertRaisesRegex(ValueError, "qty"):
            build.build_jar(spec, str(Path(work, "bad.jar")))

    def test_verify_bad_archive_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work, "bad.jar")
            with zipfile.ZipFile(path, "w") as jar:
                jar.writestr("metaInfo", b"")
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(cli.main(["verify", str(path)]), 1)
            self.assertFalse(json.loads(output.getvalue())["ok"])

    def test_corrupt_query_payload(self):
        with tempfile.TemporaryDirectory() as work:
            src = Path(work, "source.jar")
            dst = Path(work, "bad.jar")
            build.build_jar(SPEC, str(src))
            with zipfile.ZipFile(src) as source, zipfile.ZipFile(dst, "w") as dest:
                for entry in source.namelist():
                    dest.writestr(entry, b"bad" if entry.startswith("Query-") else source.read(entry))
            self.assertFalse(verify.verify_jar(dst)["ok"])


@unittest.skipUnless(importlib.util.find_spec("sqlglot"), "install requirements-preflight.txt")
class PreflightTest(unittest.TestCase):
    def check(self, query, ddl=DDL):
        from vdbi.preflight import check
        return check(dict(SPEC, data=dict(DATA, **query)), ddl)

    def test_optional_filter_and_cte(self):
        query = {"params": ["LINE"], "sql": """WITH a AS (SELECT qty FROM ads.metrics
            WHERE 1=1 <LINE> AND line=?{LINE} </LINE>) SELECT SUM(qty) AS 产量 FROM a"""}
        self.assertEqual(self.check(query)["problems"], [])
        self.assertFalse(self.check(query, DDL.replace("line VARCHAR", "line2 VARCHAR"))["ok"])
        self.assertFalse(self.check(dict(query, params=[]))["ok"])

    def test_sql_literals_and_comparisons(self):
        self.assertTrue(self.check({"sql": """select sum(qty) as 产量 from ads.metrics
            where qty < 5 and qty > 0 and line <> '?{unused}' /* <x> */"""})["ok"])

    def test_missing_source_or_output_and_wrong_type(self):
        for bad in [DATA["sql"].replace("qty", "typo"), DATA["sql"].replace("产量", "数量"),
                    "SELECT COUNT(*) AS 产量 FROM ads.absent", "select t.* from ads.metrics t"]:
            self.assertFalse(self.check({"sql": bad})["ok"], bad)
        self.assertTrue(self.check({"sql": DATA["sql"].replace("qty", "line")})["warnings"])
        self.assertFalse(self.check({}, DDL.replace("ads.", ""))["ok"])

    def test_build_with_bad_ddl_stops_before_writing(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work, "spec.json")
            path.write_text(json.dumps(SPEC), encoding="utf-8")
            ddl = Path(work, "ads.sql")
            ddl.write_text(DDL.replace("qty", "other"), encoding="utf-8")
            out = Path(work, "out.jar")
            with redirect_stdout(io.StringIO()) as output:
                status = cli.main(["build", str(path), "--ddl", str(ddl), "-o", str(out)])
            self.assertEqual(status, 1)
            self.assertIn("qty", json.loads(output.getvalue())["problems"][0])
            self.assertFalse(out.exists())

    def test_multi_query_isolation(self):
        from vdbi.preflight import check
        other = dict(DATA, name="产线", columns=[{"name": "产线"}],
                     sql="select line as 产线 from ads.metrics")
        spec = dict(SPEC, data={"mode": "live", "queries": [DATA, other]},
                    elements=[dict(SPEC["elements"][0], query=1)])
        self.assertIn("没有输出列", check(spec, DDL)["problems"][0])


@unittest.skipUnless(importlib.util.find_spec("sqlglot"), "install requirements-preflight.txt")
class Build11PreflightTest(unittest.TestCase):
    def test_rejects_bad_ddl_before_creating_jar(self):
        with tempfile.TemporaryDirectory() as work:
            spec = Path(work, "spec.json")
            spec.write_text(json.dumps(SPEC), encoding="utf-8")
            ddl = Path(work, "ads.sql")
            ddl.write_text(DDL.replace("qty", "other"), encoding="utf-8")
            out = Path(work, "out.jar")
            with redirect_stdout(io.StringIO()) as output:
                status = cli.main(["build11", str(spec), "--ddl", str(ddl), "-o", str(out)])
            self.assertEqual(status, 1)
            self.assertIn("qty", json.loads(output.getvalue())["problems"][0])
            self.assertFalse(out.exists())
