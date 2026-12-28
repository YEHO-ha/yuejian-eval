# -*- coding: utf-8 -*-
"""R2 document consistency checks (no network, no external release path required)."""
import glob
import io
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "docs")
REQUIRED = [
    "PRODUCT_AUDIT.md", "FEATURE_ACCEPTANCE_MATRIX.md", "UI_UX_FINAL_REPORT.md",
    "DATA_INTEGRITY_TEST_REPORT.md", "MODEL_ADAPTER_FINAL_REPORT.md",
    "WINDOWS_INSTALL_REPORT.md", "LINUX_INSTALL_REPORT.md", "FULL_REGRESSION_REPORT.md",
    "KNOWN_ISSUES.md", "ROLLBACK.md", "USER_GUIDE_CN.md", "RC7_RELEASE_GATE.md",
]


class ReleaseConsistencyTest(unittest.TestCase):
    def test_all_required_documents_present(self):
        for name in REQUIRED:
            path = os.path.join(DOCS, name)
            self.assertTrue(os.path.isfile(path), name)
            self.assertGreater(os.path.getsize(path), 100, name)

    def test_feature_matrix_f01_f40_and_counts(self):
        text = io.open(os.path.join(DOCS, "FEATURE_ACCEPTANCE_MATRIX.md"), encoding="utf-8").read()
        rows = [l for l in text.splitlines() if l.startswith("| F-")]
        self.assertEqual(len(rows), 40, "must have F-01..F-40 exactly")
        ids = [re.match(r"\| (F-\d+)", l).group(1) for l in rows]
        self.assertEqual(ids, ["F-%02d" % i for i in range(1, 41)])
        statuses = []
        for line in rows:
            cells = [c.strip() for c in line.strip("|").split("|")]
            statuses.append(cells[-1])
        self.assertEqual(statuses.count("PASS"), 38)
        self.assertEqual(statuses.count("BLOCKED"), 2)
        self.assertEqual(statuses.count("PARTIAL"), 0)
        self.assertIn("PASS：**38**", text)
        self.assertIn("BLOCKED：**2**", text)
        self.assertIn("40 项", text)
        self.assertIn("15 类", text)

    def test_release_gate_stays_conditional(self):
        text = io.open(os.path.join(DOCS, "RC7_RELEASE_GATE.md"), encoding="utf-8").read()
        self.assertIn("CONDITIONAL PASS", text)
        self.assertNotIn("结论：**PASS", text)
        for word in ("BLOCKED", "真实三分类", "OpenAI", "人工试用", "粤语三态"):
            self.assertIn(word, text)

    def test_screenshots_count_and_theme_states(self):
        shots = glob.glob(os.path.join(DOCS, "screenshots", "final_*.png"))
        self.assertGreaterEqual(len(shots), 15)
        names = {os.path.basename(p) for p in shots}
        for expected in ("final_1366_dark_home.png", "final_1366_dark_work.png",
                         "final_1366_dark_infer.png", "final_empty_data_1366.png",
                         "final_error_work_1366.png"):
            self.assertIn(expected, names)

    def test_ui_report_has_r2_evidence(self):
        text = io.open(os.path.join(DOCS, "UI_UX_FINAL_REPORT.md"), encoding="utf-8").read()
        for token in ("R2", "深色", "空数据", "错误状态", "#themeBtn"):
            self.assertIn(token, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
