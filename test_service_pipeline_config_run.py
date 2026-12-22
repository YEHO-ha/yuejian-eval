import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402


class ConfigRunTest(unittest.TestCase):
    def test_end_to_end_config(self):
        d = tempfile.mkdtemp()
        probs = os.path.join(d, "p.jsonl")
        with open(probs, "w", encoding="utf-8") as fh:
            for i, (p, g) in enumerate([([0.95, 0.03, 0.02], "supports"), ([0.1, 0.85, 0.05], "refutes")]):
                fh.write(json.dumps({"id": str(i), "order": ["supports", "refutes", "insufficient"], "probs": p, "gold": g}) + "\n")
        cfg = os.path.join(d, "cfg.json")
        with open(cfg, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"A": {"probs": "p.jsonl", "mode": "argmax", "conf": 0.9}}}, fh)
        out = os.path.join(d, "out.json")
        html = os.path.join(d, "out.html")
        rc = sp.main(["--config", cfg, "--out", out, "--html", html, "--out-dir", os.path.join(d, "sc")])
        self.assertEqual(rc, 0)
        rep = json.load(open(out, encoding="utf-8"))
        self.assertEqual(rep["scenarios"]["A"]["model_acc"], 1.0)
        self.assertTrue(os.path.exists(os.path.join(d, "sc", "A.json")))
        self.assertTrue(os.path.getsize(html) > 200)

    def test_requires_probs_or_config(self):
        with self.assertRaises(SystemExit):
            sp.main([])


if __name__ == "__main__":
    unittest.main()
