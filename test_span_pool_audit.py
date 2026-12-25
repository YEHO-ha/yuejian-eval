# -*- coding: utf-8 -*-
import json, os, sys, tempfile, subprocess
import unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import span_pool_audit as spa  # noqa: E402
TOOL = os.path.join(HERE, "tools", "span_pool_audit.py")


def _rows():
    return [
        {"bucket": "normal", "answer": "abcdefgh", "spans": []},
        {"bucket": "normal", "answer": "abcdefgh", "spans": []},
        {"bucket": "proof", "answer": "abcdefgh", "spans": [{"start": 1, "end": 3}]},
        {"bucket": "proof", "answer": "abcdefgh", "spans": [[2, 5], [4, 6]]},
        {"bucket": "bad", "answer": "abc", "spans": [[0, 9]]},   # out of bounds
    ]


class T(unittest.TestCase):
    def test_per_bucket_ratios_and_dilution(self):
        rep = spa.audit(_rows(), min_ratio=0.5)
        b = rep["buckets"]
        self.assertEqual(b["normal"]["n"], 2)
        self.assertEqual(b["normal"]["span_bearing"], 0)
        self.assertTrue(b["normal"]["diluted"])
        self.assertAlmostEqual(b["proof"]["span_bearing_ratio"], 1.0)
        self.assertFalse(b["proof"]["diluted"])
        self.assertEqual(b["proof"]["total_spans"], 3)
        self.assertEqual(b["bad"]["coord_bad"], 1)
        self.assertIn("normal", rep["diluted_buckets"])

    def test_cli_exit_1_when_diluted(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "p.jsonl")
        open(p, "w", encoding="utf-8").write("\n".join(json.dumps(r) for r in _rows()))
        pr = subprocess.run([sys.executable, TOOL, "--in", p, "--min-ratio", "0.5"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(pr.returncode, 1)  # diluted bucket present
        rep = json.loads(pr.stdout)
        self.assertIn("diluted_buckets", rep)

    def test_clean_pool_exit_0(self):
        rows = [{"bucket": "x", "answer": "abc", "spans": [[0, 1]]} for _ in range(3)]
        rep = spa.audit(rows)
        self.assertEqual(rep["diluted_buckets"], [])


if __name__ == "__main__":
    unittest.main()
