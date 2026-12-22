"""Review pack: the measured numbers and the must-not-claim list have to travel together."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import review_pack as rp  # noqa: E402

PROBS = os.path.join(HERE, "examples", "stress_tasks", "probs600.jsonl")
DATA = os.path.join(HERE, "examples", "stress_tasks", "task_pairs_600.jsonl")


class UnverifiedListTest(unittest.TestCase):
    def test_the_list_names_the_things_we_must_not_claim(self):
        items = " ".join(u["item"] for u in rp.UNVERIFIED)
        for must in ("专家金标", "粤语三态", "R09", "PyPI", "macOS", "超过原生大模型"):
            self.assertIn(must, items)
        for u in rp.UNVERIFIED:
            self.assertTrue(u["why"], "every unverified item needs a reason")

    def test_falsified_mechanisms_are_recorded(self):
        self.assertGreaterEqual(len(rp.FALSIFIED), 9)
        self.assertIn("W25 难度分层/单信号排序", rp.FALSIFIED)


class BuildTest(unittest.TestCase):
    def test_routing_numbers_come_from_the_pipeline(self):
        pack = rp.build(probs_path=PROBS, data_path=DATA, subjects=["demo"])
        r = pack["sections"]["routing"]
        self.assertEqual(r["n"], 600)
        self.assertAlmostEqual(r["model_acc"], 0.805, places=3)
        self.assertGreater(r["auto_acc"], r["model_acc"])
        self.assertEqual(r["auto_n"] + r["human_n"], 600)

    def test_missing_inputs_degrade_gracefully(self):
        pack = rp.build()
        self.assertNotIn("routing", pack["sections"])
        self.assertFalse(pack["sections"]["pilot"]["present"])
        self.assertFalse(pack["sections"]["audit"]["present"])
        self.assertTrue(pack["reproduce"])           # commands always present
        html = rp.to_html(pack)
        self.assertIn("未提供概率文件", html)

    def test_pilot_and_audit_sections_report_gaps(self):
        with tempfile.TemporaryDirectory() as td:
            items = os.path.join(td, "pilot_items.jsonl")
            with open(items, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "a", "claim": "c", "evidence": "e", "label": None}, ensure_ascii=False) + "\n")
            audit = os.path.join(td, "g.json")
            with open(audit, "w", encoding="utf-8") as fh:
                json.dump({"monotone_decline": False, "spread_pp": 11.0, "verdict": "nope", "tiers": []}, fh)
            pack = rp.build(pilot_dir=td, audit_json=audit)
            self.assertTrue(pack["sections"]["pilot"]["blind"])
            self.assertFalse(pack["sections"]["pilot"]["annotated"])
            self.assertFalse(pack["sections"]["audit"]["monotone"])
            html = rp.to_html(pack)
            self.assertIn("是否已有标注</td><td>否", html)
            self.assertIn("不得宣称", html)


class XlingTest(unittest.TestCase):
    def test_cross_language_section_reports_both_slices(self):
        yue = os.path.join(HERE, "examples", "canto_legal", "canto_test360_probs.jsonl")
        if not os.path.exists(yue):
            self.skipTest("cantonese fixture not shipped")
        pack = rp.build(xling=["zh600=" + PROBS, "yue360=" + yue])
        xs = pack["sections"]["xling"]
        self.assertEqual([x["name"] for x in xs], ["zh600", "yue360"])
        zh, yue_row = xs
        self.assertEqual(zh["n"], 600)
        self.assertEqual(yue_row["n"], 360)
        # the whole point: a Chinese-calibrated threshold must not look healthy on Cantonese
        self.assertGreater(zh["auto_acc"], yue_row["auto_acc"])
        self.assertGreater(zh["auto_coverage"], yue_row["auto_coverage"])
        html = rp.to_html(pack)
        self.assertIn("跨语言切片", html)
        self.assertIn("yue360", html)

    def test_xling_absent_when_not_requested(self):
        pack = rp.build(probs_path=PROBS)
        self.assertNotIn("xling", pack["sections"])


class HtmlTest(unittest.TestCase):
    def test_html_is_self_contained_and_warns(self):
        pack = rp.build(probs_path=PROBS, data_path=DATA)
        html = rp.to_html(pack)
        self.assertTrue(html.startswith("<!doctype html"))
        self.assertNotIn("http://", html)             # offline: no external assets
        self.assertNotIn("https://", html)
        self.assertIn("不得超出这两张表", html)
        self.assertIn("复现命令", html)

    def test_cli_writes_both_files(self):
        with tempfile.TemporaryDirectory() as td:
            rc = rp.main(["--probs", PROBS, "--data", DATA, "--out-dir", td, "--subject", "t"])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(os.path.join(td, "review_pack.json")))
            self.assertTrue(os.path.exists(os.path.join(td, "review_pack.html")))


if __name__ == "__main__":
    unittest.main()
