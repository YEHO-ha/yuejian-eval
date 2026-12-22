import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import xling_probe as xp  # noqa: E402


def dump(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


class XlingProbeTest(unittest.TestCase):
    def test_one_sided_degradation(self):
        a = [{"id": "1", "probs": [0.9, 0.05, 0.05], "gold": "supports"},
             {"id": "2", "probs": [0.1, 0.85, 0.05], "gold": "refutes"},
             {"id": "3", "probs": [0.05, 0.05, 0.9], "gold": "insufficient"}]
        b = [{"id": "1", "probs": [0.9, 0.05, 0.05], "gold": "supports"},
             {"id": "2", "probs": [0.8, 0.1, 0.1], "gold": "refutes"},
             {"id": "3", "probs": [0.05, 0.05, 0.9], "gold": "insufficient"}]
        rep = xp.compare_conditions(a, b)
        self.assertEqual(rep["n_common"], 3)
        self.assertAlmostEqual(rep["a"]["acc"], 1.0)
        self.assertAlmostEqual(rep["b"]["acc"], 0.6667, places=3)
        self.assertAlmostEqual(rep["delta_pp"], -33.33, places=2)
        self.assertEqual(rep["transitions"]["a_right_b_wrong"], 1)
        self.assertEqual(rep["transitions"]["a_wrong_b_right"], 0)
        self.assertEqual(rep["asymmetry"], 1)

    def test_order_field_is_honoured(self):
        a = [{"id": "1", "order": ["supports", "insufficient", "refutes"], "probs": [0.1, 0.2, 0.7], "gold": "refutes"}]
        rep = xp.compare_conditions(a, a)
        self.assertAlmostEqual(rep["a"]["acc"], 1.0)

    def test_missing_gold_ignored(self):
        a = [{"id": "1", "probs": [0.9, 0.05, 0.05]}, {"id": "2", "probs": [0.1, 0.8, 0.1], "gold": "refutes"}]
        rep = xp.compare_conditions(a, a)
        self.assertEqual(rep["a"]["n"], 1)

    def test_no_shared_ids_raises(self):
        with self.assertRaises(ValueError):
            xp.compare_conditions([{"id": "1", "probs": [1, 0, 0]}], [{"id": "2", "probs": [1, 0, 0]}])

    def test_cli_md(self):
        d = tempfile.mkdtemp()
        pa, pb, md, oj = (os.path.join(d, n) for n in ("a.jsonl", "b.jsonl", "r.md", "r.json"))
        dump(pa, [{"id": "1", "probs": [0.9, 0.05, 0.05], "gold": "supports"}])
        dump(pb, [{"id": "1", "probs": [0.05, 0.9, 0.05], "gold": "supports"}])
        with contextlib.redirect_stdout(io.StringIO()):
            rc = xp.main(["--a", pa, "--b", pb, "--md", md, "--out", oj])
        self.assertEqual(rc, 0)
        self.assertIn("跨条件一致性探针", open(md, encoding="utf-8").read())
        self.assertEqual(json.load(open(oj, encoding="utf-8"))["asymmetry"], 1)
    def test_by_group_split(self):
        a = [{"id": "1", "probs": [0.9, 0.05, 0.05], "gold": "supports"},
             {"id": "2", "probs": [0.1, 0.85, 0.05], "gold": "refutes"}]
        b = [{"id": "1", "probs": [0.05, 0.9, 0.05], "gold": "supports"},
             {"id": "2", "probs": [0.1, 0.85, 0.05], "gold": "refutes"}]
        rep = xp.compare_conditions(a, b, groups={"1": "supports", "2": "refutes"})
        self.assertEqual(rep["by_group"]["supports"]["n"], 1)
        self.assertAlmostEqual(rep["by_group"]["supports"]["a_acc"], 1.0)
        self.assertAlmostEqual(rep["by_group"]["supports"]["b_acc"], 0.0)
        self.assertEqual(rep["by_group"]["supports"]["a_right_b_wrong"], 1)
        self.assertEqual(rep["by_group"]["refutes"]["delta_pp"], 0.0)

    def test_cli_meta_md_table(self):
        d = tempfile.mkdtemp()
        pa, pb, pm, md = (os.path.join(d, n) for n in ("a.jsonl", "b.jsonl", "m.jsonl", "r.md"))
        dump(pa, [{"id": "1", "probs": [0.9, 0.05, 0.05], "gold": "supports"}])
        dump(pb, [{"id": "1", "probs": [0.05, 0.9, 0.05], "gold": "supports"}])
        dump(pm, [{"id": "1", "group": "g1"}])
        with contextlib.redirect_stdout(io.StringIO()):
            rc = xp.main(["--a", pa, "--b", pb, "--meta", pm, "--md", md])
        self.assertEqual(rc, 0)
        text = open(md, encoding="utf-8").read()
        self.assertIn("分组", text)
        self.assertIn("g1", text)


if __name__ == "__main__":
    unittest.main()
