"""workspace.init_workspace / workspace_status 的结构自测。

运行： python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from vdbi import workspace as W  # noqa: E402

README_SECTIONS = [
    "## 1. 这是什么",
    "## 2. 数据",
    "## 3. 页面结构（元素清单）",
    "## 4. 当前状态",
    "## 5. 怎么改（最常见的三类需求）",
    "## 6. 怎么生成 + 验证",
    "## 7. 产物清单",
    "## 8. 接手检查单",
]


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ws_")
        self.page = os.path.join(self.tmp, "工艺参数与质量相关性分析")
        os.makedirs(self.page)
        # 上游资料，验证 README 会列出来
        with open(os.path.join(self.page, "DDL_x.sql"), "w"):
            pass

    def test_init_creates_all_files(self):
        work, created = W.init_workspace(
            self.page, title="工艺参数与质量相关性分析", page_name="工艺参数与质量相关性分析",
            table="dws_fd5_parameter_dependency_d_full", purpose="看参数与质量的关系")
        self.assertEqual(os.path.basename(work), "yonghong")
        for name in ("README.md", "NOTES.md", "spec.json", "build.sh"):
            self.assertTrue(os.path.exists(os.path.join(work, name)), name)
        for sub in ("data", "out", "img"):
            self.assertTrue(os.path.isdir(os.path.join(work, sub)), sub)
        self.assertIn("spec.json", created)

    def test_readme_has_eight_sections_and_upstream(self):
        work, _ = W.init_workspace(self.page, title="T", table="tbl", purpose="p")
        with open(os.path.join(work, "README.md"), encoding="utf-8") as f:
            text = f.read()
        for sec in README_SECTIONS:
            self.assertIn(sec, text)
        self.assertIn("DDL_x.sql", text)      # 上游文件被枚举
        self.assertIn("tbl", text)

    def test_spec_is_valid_json_and_named(self):
        work, _ = W.init_workspace(self.page, title="T", page_name="页面A", table="tbl")
        with open(os.path.join(work, "spec.json"), encoding="utf-8") as f:
            spec = json.load(f)
        self.assertEqual(spec["name"], "页面A")
        self.assertIn("tbl", spec["data"]["sql"])
        self.assertTrue(any(e["kind"] == "chart" for e in spec["elements"]))

    def test_from_spec_copies_and_renames(self):
        src = os.path.join(self.tmp, "src.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump({"name": "旧页", "data": {"name": "q", "sql": "select 1", "columns": []},
                       "elements": []}, f)
        work, _ = W.init_workspace(self.page, page_name="新页", from_spec=src)
        with open(os.path.join(work, "spec.json"), encoding="utf-8") as f:
            spec = json.load(f)
        self.assertEqual(spec["name"], "新页")
        self.assertEqual(spec["data"]["name"], "q")   # 其它字段保留

    def test_build11_from_spec_preserves_data_connection(self):
        src = os.path.join(self.tmp, "src11.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump({"name": "旧页", "data": {"connection": "永洪填报", "name": "q",
                       "folder": "指定目录", "columns": []}, "elements": []}, f)
        work, _ = W.init_workspace(self.page, page_name="新页", from_spec=src, builder="build11")
        with open(os.path.join(work, "spec.json"), encoding="utf-8") as f:
            data = json.load(f)["data"]
        self.assertEqual(data["connection"], "永洪填报")
        self.assertEqual(data["folder"], "指定目录")

    def test_build11_script_requires_opt_in_to_product_check(self):
        work, _ = W.init_workspace(self.page, page_name="页面A", builder="build11")
        with open(os.path.join(work, "build.sh"), encoding="utf-8") as f:
            body = f.read()
        self.assertIn('VDBI_JAVA_CHECK_11:-0', body)
        self.assertNotIn('|| echo', body)

    def test_build_sh_is_executable_and_has_pythonpath(self):
        work, _ = W.init_workspace(self.page, page_name="页面A")
        sh = os.path.join(work, "build.sh")
        self.assertTrue(os.access(sh, os.X_OK))
        with open(sh, encoding="utf-8") as f:
            body = f.read()
        self.assertIn("PYTHONPATH=", body)
        self.assertIn("vdbi.cli build", body)
        self.assertIn("页面A.jar", body)

    def test_status_reports_missing_jar_then_ok(self):
        work, _ = W.init_workspace(self.page, page_name="页面A")
        info = W.workspace_status(self.page)
        self.assertTrue(info["exists"])
        self.assertTrue(any("out/ 里还没有 jar" in p for p in info["problems"]))

        jar = os.path.join(work, "out", "页面A.jar")
        with open(jar, "wb"):
            pass
        future = time.time() + 5
        os.utime(jar, (future, future))
        info = W.workspace_status(self.page)
        self.assertEqual(info["problems"], [])

    def test_status_flags_stale_jar(self):
        work, _ = W.init_workspace(self.page, page_name="页面A")
        jar = os.path.join(work, "out", "页面A.jar")
        with open(jar, "wb"):
            pass
        later = time.time() + 5
        os.utime(os.path.join(work, "spec.json"), (later, later))
        info = W.workspace_status(self.page)
        self.assertTrue(any("jar 比 spec 旧" in p for p in info["problems"]))

    def test_missing_workdir(self):
        info = W.workspace_status(os.path.join(self.tmp, "nope"))
        self.assertFalse(info["exists"])


if __name__ == "__main__":
    unittest.main()
