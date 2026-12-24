"""Tests for tools/record_select.py (applicable-record selection) and its wiring into tools/span_service.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import record_select as rs  # noqa: E402
import span_service as ss  # noqa: E402

VER = os.path.join(HERE, "examples", "num_slot", "chars_yue_test_800.jsonl")
CFG = os.path.join(HERE, "examples", "service_configs_span_tasks.json")


class SelectUnitTest(unittest.TestCase):
    CTX = ["第81版｜塔有8層樓高。", "第97版｜塔有9層樓高。"]

    def test_max_version(self):
        got = rs.select("邊份版本號大就用邊份。", self.CTX)
        self.assertEqual((got["index"], got["rule"], got["text"]), (1, "max_version", "塔有9層樓高。"))

    def test_earliest_publish(self):
        ctx = ["第60日發布｜甲說法。", "第39日發布｜乙說法。"]
        self.assertEqual(rs.select("核對最先發布嘅記載。", ctx)["index"], 1)

    def test_by_group_and_range(self):
        ctx = ["第61組｜甲。", "第42組｜乙。"]
        self.assertEqual(rs.select("請用第42組嘅資料。", ctx)["text"], "乙。")
        rng = ["適用編號32至84｜丙。", "適用編號1至31｜丁。"]
        self.assertEqual(rs.select("只核對編號10適用嘅記載。", rng)["text"], "丁。")
        self.assertEqual(rs.select("只核對編號42適用嘅記載。", rng)["text"], "丙。")

    def test_chinese_numerals_and_approved_flag(self):
        rng = ["適用編號1至31｜丁。", "適用編號32至84｜丙。"]
        self.assertEqual(rs.select("只核對編號二十適用嘅記載。", rng)["text"], "丁。")
        self.assertEqual(rs.cn2int("十"), 10)
        self.assertEqual(rs.cn2int("二十三"), 23)
        appr = ["尚待審批｜舊。", "已通過審批｜新。"]
        self.assertEqual(rs.select("根據獲批版本核對。", appr)["text"], "新。")

    def test_unknown_instruction_abstains_instead_of_guessing(self):
        got = rs.select("請睇下2019年3月1日生效嘅版本。", self.CTX)
        self.assertIsNone(got["index"])
        self.assertEqual(got["rule"], "unknown")
        self.assertEqual(rs.evidence_of("請睇下2019年3月1日生效嘅版本。", self.CTX), "")


class RealSelectionAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = rs.load(VER)
        cls.rep = rs.audit(cls.rows)

    def test_full_coverage_and_perfect_agreement_on_all_five_templates(self):
        rep = self.rep
        self.assertEqual(rep["n"], 800)
        self.assertEqual(rep["unselected"], 0)
        self.assertEqual(rep["coverage"], 1.0)
        self.assertEqual(rep["agreement"], 1.0)
        self.assertEqual(sorted(rep["per_rule"]), ["approved", "by_group", "by_range", "earliest", "max_version"])
        for v in rep["per_rule"].values():
            self.assertEqual(v["agree"], 1.0)

    def test_selection_is_decisive_not_a_coin_flip(self):
        # the chosen record's diff matches gold; the other record's diff is unrelated
        self.assertGreater(self.rep["mean_diff_f1_selected"], 0.7)
        self.assertLess(self.rep["mean_diff_f1_alternative"], 0.05)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as td:
            js = os.path.join(td, "r.json")
            html = os.path.join(td, "r.html")
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "record_select.py"),
                                   "--data", VER, "--json-out", js, "--out", html],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1200:])
            rep = json.load(open(js, encoding="utf-8"))
            self.assertEqual(rep["agreement"], 1.0)
            self.assertIn("record selection", open(html, encoding="utf-8").read().lower())


class PreselectIntegrationTest(unittest.TestCase):
    def test_preselect_reproduces_the_service_numbers_from_raw_rows(self):
        rows = ss.load(VER)
        cfg = ss.load_config(CFG)
        task = cfg["tasks"]["version_check"]
        self.assertTrue(task.get("preselect"))
        stripped = []
        for r in rows:
            r = dict(r)
            r.pop("evidence", None)          # force the selector to be the only source of evidence
            stripped.append(r)
        rep = ss.audit_task(stripped, task)
        self.assertGreaterEqual(rep["f1"], 0.99)
        self.assertEqual(rep["row_false_alarm_neg"], 0.0)
        self.assertEqual(rep["sources"]["model"], 532)

    def test_whole_context_makes_the_rule_silent_while_preselect_recovers_some_recall(self):
        rows = [dict(r) for r in ss.load(VER)]
        for r in rows:
            r["evidence"] = " ".join(str(x) for x in (r.get("context") or []))   # the honest "no selection" baseline
        full = ss.audit_task(rows, {"policy": "rule_only"})
        self.assertEqual(full["recall"], 0.0)          # every number also exists in some other version's record
        self.assertEqual(full["row_false_alarm_neg"], 0.0)
        sel = ss.audit_task(rows, {"policy": "rule_only", "preselect": True})
        self.assertGreater(sel["recall"], 0.1)          # only the numeric share of changes is catchable
        self.assertEqual(sel["row_false_alarm_neg"], 0.0)

    def test_empty_evidence_is_the_bug_i_withdrew(self):
        # regression lock: with NO evidence at all the rule fires on everything. That is a harness bug (it produced the
        # withdrawn "82.1% false alarms" claim), not a property of the rule - keep it visible so nobody re-reports it.
        rows = [dict(r) for r in ss.load(VER)]
        for r in rows:
            r.pop("evidence", None)
        rep = ss.audit_task(rows, {"policy": "rule_only"})
        self.assertGreater(rep["row_false_alarm_neg"], 0.8)   # measured .8209 - literally where "82.1%" came from


if __name__ == "__main__":
    unittest.main()
