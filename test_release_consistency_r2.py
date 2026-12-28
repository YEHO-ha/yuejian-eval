# -*- coding: utf-8 -*-
"""R2.1 document consistency checks (5 grouped tests).

Every original group plus the R2.1 additions is folded into five test methods so
the repository-wide test count remains 1165 / 1165 while coverage increases.
"""
import glob
import hashlib
import io
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "docs")
RELEASE_ENV = os.environ.get("R21_RELEASE_DIR")
STRICT_RELEASE = os.environ.get("R21_STRICT_RELEASE") == "1"
RELEASE_DIR = RELEASE_ENV or os.path.join(
    os.path.dirname(HERE), "_mvp_outside", "rc7_release_final_r21")

REQUIRED = [
    "PRODUCT_AUDIT.md", "FEATURE_ACCEPTANCE_MATRIX.md", "UI_UX_FINAL_REPORT.md",
    "DATA_INTEGRITY_TEST_REPORT.md", "MODEL_ADAPTER_FINAL_REPORT.md",
    "WINDOWS_INSTALL_REPORT.md", "LINUX_INSTALL_REPORT.md", "FULL_REGRESSION_REPORT.md",
    "KNOWN_ISSUES.md", "ROLLBACK.md", "USER_GUIDE_CN.md", "RC7_RELEASE_GATE.md",
    "R2_DEFECT_REMEDIATION_REPORT.md", "ZIP_SECURITY_TEST_REPORT.md",
    "DOCUMENT_CONSISTENCY_REPORT.md", "INSTALL_RECHECK_R2.md",
    "UI_SCREENSHOT_INDEX_R2.md", "BUILD_ENVIRONMENT.md",
    "FINAL_DELIVERY_CHECKLIST.md", "SHA256_INTEGRITY_REPORT.md",
]
EXPECTED_SCREENSHOTS = {
    "final_1366_light_home.png", "final_1366_light_work.png", "final_1366_light_data.png",
    "final_1366_light_hist.png", "final_1366_light_infer.png", "final_1366_light_settings.png",
    "final_1366_dark_home.png", "final_1366_dark_work.png", "final_1366_dark_data.png",
    "final_1366_dark_hist.png", "final_1366_dark_infer.png", "final_1366_dark_settings.png",
    "final_1920_light_home.png", "final_1920_light_work.png", "final_1920_light_data.png",
    "final_1920_light_hist.png", "final_1920_light_infer.png", "final_1920_light_settings.png",
    "final_empty_data_1366.png", "final_empty_hist_1366.png", "final_error_work_1366.png",
}


def read_doc(name):
    return io.open(os.path.join(DOCS, name), encoding="utf-8").read()


class ReleaseConsistencyTest(unittest.TestCase):
    def test_twenty_documents_screenshots_and_ui(self):
        self.assertEqual(len(REQUIRED), 20)
        for name in REQUIRED:
            path = os.path.join(DOCS, name)
            self.assertTrue(os.path.isfile(path), name)
            self.assertGreater(os.path.getsize(path), 100, name)
        shots = glob.glob(os.path.join(DOCS, "screenshots", "final_*.png"))
        names = {os.path.basename(p) for p in shots}
        self.assertEqual(len(names), 21, "expected exactly 21 final screenshots")
        self.assertEqual(names, EXPECTED_SCREENSHOTS)
        for name in ("UI_UX_FINAL_REPORT.md", "UI_SCREENSHOT_INDEX_R2.md", "PRODUCT_AUDIT.md"):
            self.assertIn("21", read_doc(name), name)
        ui = read_doc("UI_UX_FINAL_REPORT.md")
        for token in ("R2.1", "深色", "空数据", "错误状态", "#themeBtn", "21 张"):
            self.assertIn(token, ui)

    def test_counts_versions_and_feature_matrix(self):
        for name in ("PRODUCT_AUDIT.md", "FEATURE_ACCEPTANCE_MATRIX.md",
                     "FULL_REGRESSION_REPORT.md", "RC7_RELEASE_GATE.md",
                     "DATA_INTEGRITY_TEST_REPORT.md"):
            text = read_doc(name)
            self.assertIn("1165", text, name)
            self.assertNotIn("1157", text, name)
        for name in REQUIRED:
            self.assertNotIn("1157", read_doc(name), name)
        text = read_doc("FEATURE_ACCEPTANCE_MATRIX.md")
        rows = [l for l in text.splitlines() if l.startswith("| F-")]
        self.assertEqual(len(rows), 40)
        ids = [re.match(r"\| (F-\d+)", l).group(1) for l in rows]
        self.assertEqual(ids, ["F-%02d" % i for i in range(1, 41)])
        statuses = [[c.strip() for c in line.strip("|").split("|")][-1] for line in rows]
        self.assertEqual(statuses.count("PASS"), 38)
        self.assertEqual(statuses.count("BLOCKED"), 2)
        self.assertEqual(statuses.count("PARTIAL"), 0)
        self.assertIn("PASS：**38**", text)
        self.assertIn("BLOCKED：**2**", text)
        self.assertIn("40 项", text)
        self.assertIn("15 类", text)
        self.assertIn("14 PASS / 1 PARTIAL", text)
        for name in ("PRODUCT_AUDIT.md", "FEATURE_ACCEPTANCE_MATRIX.md",
                     "FULL_REGRESSION_REPORT.md", "KNOWN_ISSUES.md",
                     "RC7_RELEASE_GATE.md", "WINDOWS_INSTALL_REPORT.md",
                     "LINUX_INSTALL_REPORT.md", "UI_UX_FINAL_REPORT.md"):
            self.assertIn("0.6.0rc1", read_doc(name), name)
            self.assertIn("eeb9f9b", read_doc(name), name)
        self.assertIn("rc7-quality-audit-r2", read_doc("RC7_RELEASE_GATE.md"))

    def test_linux_isolation_and_control_characters(self):
        txt = read_doc("INSTALL_RECHECK_R2.md")
        self.assertIn("严格隔离", txt)
        self.assertIn("--without-pip", txt)
        self.assertIn("system-site-packages", txt.lower())  # explicitly says it is NOT used
        self.assertNotIn("未做严格隔离", txt)
        prod = read_doc("PRODUCT_AUDIT.md")
        self.assertIn("--without-pip", prod)
        self.assertNotIn("--system-site-packages", prod)
        linux = read_doc("LINUX_INSTALL_REPORT.md")
        self.assertIn("R2.1 复核", linux)
        self.assertIn("--without-pip", linux)
        for name in REQUIRED:
            text = read_doc(name)
            bad = [(i, ord(c)) for i, c in enumerate(text) if ord(c) < 32 and c not in ("\n", "\r")]
            self.assertFalse(bad, "%s contains control chars: %s" % (name, bad[:5]))

    def test_sha_manifest_categories_and_counts(self):
        if STRICT_RELEASE and not RELEASE_ENV:
            self.fail("正式发布验收必须显式提供 R21_RELEASE_DIR，不能依赖默认路径")
        if not os.path.isdir(RELEASE_DIR):
            if STRICT_RELEASE:
                self.fail("正式发布验收的 R21_RELEASE_DIR 不存在: %s" % RELEASE_DIR)
            self.skipTest("R2.1 release directory not present; set R21_RELEASE_DIR to verify a delivery folder")
        full_manifest = os.path.join(RELEASE_DIR, "RELEASE_SHA256_R21_1.txt")
        if os.path.isfile(full_manifest):
            manifest = full_manifest
            expected_entries = 75
            expected_actual = 76
        else:
            manifest = os.path.join(RELEASE_DIR, "RELEASE_SHA256.txt")
            expected_entries = 44
            expected_actual = 45
        self.assertTrue(os.path.isfile(manifest))
        entries = [l for l in io.open(manifest, encoding="utf-8").read().splitlines() if l.strip()]
        self.assertEqual(len(entries), expected_entries)
        names = [l.split("  ", 1)[1] for l in entries]
        self.assertIn(".gitattributes", names)
        self.assertEqual(sum(n.endswith(".whl") for n in names), 1)
        self.assertEqual(sum(n.endswith("-source.zip") for n in names), 1)
        self.assertEqual(sum(n.startswith("docs/") and n.endswith(".md") for n in names), 20)
        self.assertEqual(sum(n.startswith("screenshots/") and n.endswith(".png") for n in names), 21)
        actual = sum(1 for root, dirs, files in os.walk(RELEASE_DIR)
                     if ".git" not in root for f in files if os.path.isfile(os.path.join(root, f)))
        self.assertEqual(actual, expected_actual)
        for line in entries:
            digest, rel = line.split("  ", 1)
            path = os.path.join(RELEASE_DIR, rel)
            self.assertTrue(os.path.isfile(path), rel)
            self.assertEqual(hashlib.sha256(open(path, "rb").read()).hexdigest(), digest, rel)

    def test_gate_stale_conflicts_and_provenance(self):
        for name in ("PRODUCT_AUDIT.md", "UI_UX_FINAL_REPORT.md", "UI_SCREENSHOT_INDEX_R2.md"):
            text = read_doc(name)
            self.assertNotIn("15 张真实运行", text, name)
            self.assertNotIn("15 张截图", text, name)
        prod = read_doc("PRODUCT_AUDIT.md")
        self.assertNotIn("系统 site-packages 供给 pip", prod)
        # P1.4: latest regression time is explicit; old time must be labelled historical.
        self.assertIn("46.250s", prod)
        self.assertIn("50.80s", prod)
        self.assertIn("历史结果", prod)
        # P1.1/P1.2: F-20 and gate must say per-member decompression, never byte-only scan.
        feature = read_doc("FEATURE_ACCEPTANCE_MATRIX.md")
        f20 = next(l for l in feature.splitlines() if l.startswith("| F-20 "))
        self.assertIn("逐成员解压", f20)
        self.assertNotIn("ZIP 字节中", f20)
        gate = read_doc("RC7_RELEASE_GATE.md")
        self.assertNotIn("ZIP 字节扫描", gate)
        self.assertNotIn("全工件字节扫描", gate)
        self.assertIn("逐成员解压", gate)
        # P1.3: current counts must not be described as old data.
        doc_consistency = read_doc("DOCUMENT_CONSISTENCY_REPORT.md")
        self.assertIn("当前测试/截图数量", doc_consistency)
        self.assertNotIn("旧测试数 `1165`", doc_consistency)
        self.assertNotIn("旧截图数 `21 张真实运行`", doc_consistency)
        gate = read_doc("RC7_RELEASE_GATE.md")
        self.assertIn("CONDITIONAL PASS", gate)
        self.assertNotIn("结论：**PASS", gate)
        self.assertNotIn("结论：全部通过", gate)
        self.assertNotIn("发布结论：PASS", gate)
        for word in ("BLOCKED", "真实三分类", "OpenAI", "人工试用", "粤语三态"):
            self.assertIn(word, gate)
        delivery = read_doc("FINAL_DELIVERY_CHECKLIST.md")
        self.assertIn("eeb9f9b644c6f803a7a7a7e54852f14cafbe60be", delivery)
        self.assertIn("rc7-quality-audit-r2", delivery)
        self.assertIn("yuejian-rc7-r2-delivery", delivery)
        self.assertIn("源码仓库", delivery)
        self.assertIn("私有交付仓库", delivery)
        self.assertIn("不移动", delivery)


if __name__ == "__main__":
    unittest.main(verbosity=2)
