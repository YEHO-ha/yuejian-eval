# -*- coding: utf-8 -*-
"""Guard tests for SHOWCASE.md / examples/ : the documented demo tools must exist and
support --demo, and every yuejian_tools.X referenced in examples/README.md must map to a
real tools/X.py. Prevents showcase/doc rot (version-regression discipline)."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
DEMO_TOOLS = ["rel_evid_stress", "span_evid_stress", "rerank_select",
              "service_select_judge", "select_riskcov", "gen_judge_eval"]


class TestShowcaseDocs(unittest.TestCase):
    def test_demo_tools_exist_and_support_demo(self):
        for m in DEMO_TOOLS:
            p = os.path.join(ROOT, "tools", m + ".py")
            self.assertTrue(os.path.exists(p), "missing demo tool: %s" % m)
            with open(p, encoding="utf-8") as f:
                src = f.read()
            self.assertIn("--demo", src, "%s must support --demo" % m)

    def test_showcase_files_exist(self):
        for rel in ("SHOWCASE.md", "examples/README.md", "examples/run_demos.py",
                    "examples/run_demos.ps1", "examples/run_demos.sh"):
            self.assertTrue(os.path.exists(os.path.join(ROOT, rel)), "missing %s" % rel)

    def test_examples_readme_tool_names_valid(self):
        with open(os.path.join(ROOT, "examples", "README.md"), encoding="utf-8") as f:
            txt = f.read()
        names = set(re.findall(r"yuejian_tools\.([a-z0-9_]+)", txt))
        self.assertTrue(names, "no yuejian_tools.X referenced in examples/README.md")
        for n in names:
            self.assertTrue(os.path.exists(os.path.join(ROOT, "tools", n + ".py")),
                            "examples/README.md references missing tool: %s" % n)

    def test_run_demos_jobs_are_valid_tools(self):
        with open(os.path.join(ROOT, "examples", "run_demos.py"), encoding="utf-8") as f:
            src = f.read()
        mods = re.findall(r'"yuejian_tools\.([a-z0-9_]+)"', src)
        self.assertTrue(mods)
        for n in mods:
            self.assertTrue(os.path.exists(os.path.join(ROOT, "tools", n + ".py")),
                            "run_demos references missing tool: %s" % n)


if __name__ == "__main__":
    unittest.main()
