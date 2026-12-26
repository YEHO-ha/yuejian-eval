import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import holdout_gap_audit as hg  # noqa: E402


class AuditTest(unittest.TestCase):
    def test_ok_small_gap(self):
        rep = hg.audit([{"name": "zh", "dev": {"char_F1": 0.7776}, "holdout": {"char_F1": 0.7132}}])
        self.assertEqual(rep["n_ok"], 1)
        self.assertEqual(rep["n_suspect"], 0)
        self.assertFalse(rep["blocked"])

    def test_leakage_suspect(self):
        rep = hg.audit([{"name": "canto", "dev": {"char_F1": 0.9903}, "holdout": {"char_F1": 0.1352}}])
        self.assertEqual(rep["n_suspect"], 1)
        self.assertEqual(rep["flagged"], ["canto"])
        self.assertTrue(rep["blocked"])
        row = rep["models"][0]
        self.assertEqual(row["status"], "leakage_suspect")
        self.assertGreaterEqual(row["abs_gap"], 0.10)
        self.assertGreaterEqual(row["rel_gap"], 0.15)

    def test_small_high_base_fluctuation_not_flagged(self):
        # .99 -> .96 : abs .03 < .10 -> ok even though rel ~.03
        rep = hg.audit([{"name": "x", "dev": {"char_F1": 0.99}, "holdout": {"char_F1": 0.96}}])
        self.assertEqual(rep["n_suspect"], 0)

    def test_large_abs_small_rel_not_flagged(self):
        # ABS large but base high so rel small must be prevented by requiring both:
        # dev .50 -> hold .38 : abs .12 >= .10, rel .24 >= .15 -> flagged
        rep = hg.audit([{"name": "x", "dev": {"char_F1": 0.50}, "holdout": {"char_F1": 0.38}}])
        self.assertEqual(rep["n_suspect"], 1)

    def test_missing_metric(self):
        rep = hg.audit([{"name": "m", "dev": {"char_F1": 0.8}, "holdout": {}}])
        self.assertEqual(rep["n_missing"], 1)
        self.assertEqual(rep["models"][0]["status"], "missing_metric")
        self.assertFalse(rep["blocked"])

    def test_custom_metric_key(self):
        rep = hg.audit([{"name": "m", "dev": {"acc": 0.9}, "holdout": {"acc": 0.9}}], metric="acc")
        self.assertEqual(rep["n_ok"], 1)
        self.assertEqual(rep["metric"], "acc")

    def test_custom_thresholds(self):
        # .80 -> .68 : abs .12 rel .15 ; with abs_gap .15 not flagged
        rep = hg.audit([{"name": "m", "dev": {"char_F1": 0.80}, "holdout": {"char_F1": 0.68}}],
                       abs_gap=0.15, rel_gap=0.15)
        self.assertEqual(rep["n_suspect"], 0)

    def test_dev_zero_uses_abs_only(self):
        rep = hg.audit([{"name": "z", "dev": {"char_F1": 0.0}, "holdout": {"char_F1": 0.0}}])
        self.assertEqual(rep["n_ok"], 1)
        self.assertIsNone(rep["models"][0]["rel_gap"])


class CliTest(unittest.TestCase):
    def _run(self, obj):
        fd, p = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        try:
            return hg.main(["--input", p])
        finally:
            os.remove(p)

    def test_cli_clean_exit0(self):
        rc = self._run({"models": [{"name": "zh", "dev": {"char_F1": 0.7776}, "holdout": {"char_F1": 0.7132}}]})
        self.assertEqual(rc, 0)

    def test_cli_suspect_exit1(self):
        rc = self._run([{"name": "canto", "dev": {"char_F1": 0.9903}, "holdout": {"char_F1": 0.1352}}])
        self.assertEqual(rc, 1)

    def test_cli_missing_file_exit2(self):
        rc = hg.main(["--input", "does_not_exist_zzz.json"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
