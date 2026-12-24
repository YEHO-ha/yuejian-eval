"""Tests for tools/slot_num.py (deterministic numeric slot-consistency detector).

The audit test runs on the real 870-row Cantonese numeric-misattribution set shipped in examples/num_slot: 435 rows where
a number was swapped (gold span = the swapped number) and 435 clean rows.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import slot_num as sn  # noqa: E402

DATA = os.path.join(HERE, "examples", "num_slot", "yue_misattr_870.jsonl")


class ChineseNumeralTest(unittest.TestCase):
    def test_unit_numerals(self):
        self.assertEqual(sn.cn_to_int("十"), 10)
        self.assertEqual(sn.cn_to_int("十七"), 17)
        self.assertEqual(sn.cn_to_int("二百三十五"), 235)
        self.assertEqual(sn.cn_to_int("一萬二千"), 12000)
        self.assertEqual(sn.cn_to_int("兩"), 2)

    def test_year_digit_strings_are_concatenated_not_summed(self):
        self.assertEqual(sn.cn_to_int("一九九二"), 1992)
        self.assertEqual(sn.cn_to_int("二零二四"), 2024)
        self.assertEqual(sn.cn_to_int("九"), 9)

    def test_non_numerals_return_none(self):
        self.assertIsNone(sn.cn_to_int("一樣"))


class ExtractTest(unittest.TestCase):
    def test_dates_ordinals_and_percentages(self):
        got = sn.numerals("2017年1月2號，升咗12.5%，第3個")
        surfaces = [s for _, _, _, s in got]
        self.assertIn("2017", surfaces)
        self.assertIn("1", surfaces)
        self.assertIn("2", surfaces)
        self.assertIn("3", surfaces)
        vals = {v for _, _, v, _ in got}
        self.assertIn(0.125, vals)
        self.assertIn(2017.0, vals)

    def test_multiplier_units_become_values_but_not_span_text(self):
        got = sn.numerals("用咗5萬港幣同12.5%")
        pairs = [(s, v) for _, _, v, s in got]
        self.assertIn(("5", 50000.0), pairs)
        self.assertIn(("12.5%", 0.125), pairs)
        # the span covers the digits only, so a span never swallows the unit word
        span5 = [x for x in got if x[3] == "5"][0]
        self.assertEqual("用咗5萬港幣同12.5%"[span5[0]:span5[1]], "5")

    def test_thousands_separator_only_in_grouped_form(self):
        surfaces = [s for _, _, _, s in sn.numerals("1,234人 同 2017,125個")]
        self.assertIn("1,234", surfaces)      # 1,234 is one number
        self.assertIn("2017", surfaces)       # 2017,125 is a list, not two-thousand-seventeen-thousand-125
        self.assertIn("125", surfaces)
        self.assertNotIn("2017,125", surfaces)

    def test_bare_multiplier_is_not_a_number(self):
        self.assertEqual([s for _, _, _, s in sn.numerals("千萬唔好")], [])

    def test_lone_chinese_digit_inside_a_word_is_not_a_number(self):
        self.assertEqual([s for _, _, _, s in sn.numerals("呢件事一樣")], [])
        self.assertEqual([s for _, _, _, s in sn.numerals("三個人")], ["三"])


class MismatchTest(unittest.TestCase):
    def test_swapped_number_yields_a_span(self):
        spans = sn.mismatch_spans("喺1989年以佢做國歌", "喺1992年以佢做國歌")
        self.assertEqual(spans, [(1, 5)])          # "1989"
        self.assertEqual("喺1989年以佢做國歌"[1:5], "1989")

    def test_identical_text_yields_nothing(self):
        self.assertEqual(sn.mismatch_spans("總共有8個元素", "總共有8個元素"), [])

    def test_value_mode_accepts_a_different_surface_with_the_same_value(self):
        # evidence writes the year as a Chinese numeral: surface mode misses it, value mode accepts it
        self.assertEqual(sn.mismatch_spans("喺1992年", "喺一九九二年", mode="surface"), [(1, 5)])
        self.assertEqual(sn.mismatch_spans("喺1992年", "喺一九九二年", mode="value"), [])

    def test_absent_number_in_version_check_style_row_does_fire(self):
        # documents WHY this must be gated: an updated statement legitimately contains a number the evidence lacks
        self.assertTrue(sn.mismatch_spans("人口係300萬", "人口係280萬"))


class RealAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = sn.load(DATA)

    def test_shape_of_the_shipped_example(self):
        self.assertEqual(len(self.rows), 870)
        self.assertEqual(sum(1 for r in self.rows if r.get("spans")), 435)

    def test_surface_mode_is_near_ceiling_with_zero_false_alarms(self):
        rep = sn.audit(self.rows, "surface")
        self.assertGreaterEqual(rep["f1"], 0.99)
        self.assertGreaterEqual(rep["row_detect_pos"], 0.99)
        self.assertEqual(rep["row_false_alarm_neg"], 0.0)

    def test_value_mode_is_also_strong_but_not_better(self):
        rep = sn.audit(self.rows, "value")
        self.assertGreaterEqual(rep["f1"], 0.98)
        self.assertLessEqual(rep["f1"], sn.audit(self.rows, "surface")["f1"] + 1e-9)

    def test_cli_json_and_html(self):
        with tempfile.TemporaryDirectory() as td:
            js = os.path.join(td, "a.json")
            html = os.path.join(td, "a.html")
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "slot_num.py"),
                                   "--data", DATA, "--json-out", js, "--out", html],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
            rep = json.load(open(js, encoding="utf-8"))
            self.assertTrue(rep["labelled"])
            self.assertGreaterEqual(rep["f1"], 0.99)
            self.assertIn("numeric slot", open(html, encoding="utf-8").read().lower())


if __name__ == "__main__":
    unittest.main()
