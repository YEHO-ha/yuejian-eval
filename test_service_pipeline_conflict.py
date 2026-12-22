import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def prows(i, probs, gold):
    r = {"id": i, "order": ORDER, "probs": probs}
    if gold:
        r["gold"] = gold
    return r


class ConflictQueueTest(unittest.TestCase):
    def test_queue_keeps_only_rule_hit_and_low_conf(self):
        rows = [prows("a", [0.55, 0.3, 0.15], "refutes"),   # rule hit (negation) + low conf -> queue, wrong
                prows("b", [0.95, 0.03, 0.02], "supports"),  # rule hit but high conf -> excluded
                prows("c", [0.5, 0.3, 0.2], "supports")]     # no rule hit -> excluded
        data = [{"id": "a", "claim": "他不是醫生也不是老師", "evidence": "他是醫生"},
                {"id": "b", "claim": "他不是醫生也不是老師", "evidence": "他是醫生"},
                {"id": "c", "claim": "他是醫生", "evidence": "他是醫生"}]
        rep = sp.conflict_queue(rows, data, conf_min=0.9)
        ids = [x["id"] for x in rep["items"]]
        self.assertEqual(ids, ["a"])
        self.assertEqual(rep["stats"]["queue_n"], 1)
        self.assertEqual(rep["stats"]["queue_err_rate"], 1.0)
        self.assertEqual(rep["stats"]["err_recall_in_queue"], 1.0)

    def test_no_data_row_skipped_and_empty_queue(self):
        rows = [prows("x", [0.9, 0.05, 0.05], "supports")]
        rep = sp.conflict_queue(rows, [], conf_min=0.9)
        self.assertEqual(rep["stats"]["queue_n"], 0)
        self.assertIsNone(rep["stats"]["queue_err_rate"])

    def test_cli_requires_data(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(prows("a", [0.9, 0.05, 0.05], "supports")) + "\n")
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()):
                sp.main(["--probs", p, "--conflict-queue"])

    def test_cli_emits_queue(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl"); q = os.path.join(d, "d.jsonl"); out = os.path.join(d, "o.json")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(prows("a", [0.55, 0.3, 0.15], "refutes")) + "\n")
        with open(q, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": "a", "claim": "他不是醫生也不是老師", "evidence": "他是醫生"}, ensure_ascii=False) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = sp.main(["--probs", p, "--data", q, "--conflict-queue", "--out", out])
        self.assertEqual(rc, 0)
        rep = json.load(open(out, encoding="utf-8"))
        self.assertEqual(rep["conflict_queue"]["stats"]["queue_n"], 1)
    def test_config_carries_data_and_queue(self):
        import service_config as sc
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl"); q = os.path.join(d, "d.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(prows("a", [0.55, 0.3, 0.15], "refutes")) + "\n")
        with open(q, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": "a", "claim": "他不是醫生也不是老師", "evidence": "他是醫生"}, ensure_ascii=False) + "\n")
        cfg = os.path.join(d, "cfg.json")
        with open(cfg, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"E": {"probs": "p.jsonl", "data": "d.jsonl", "mode": "binary",
                                           "conf": 0.9, "margin": 0.0, "conflict_queue": True}}}, fh)
        got = sc.load(cfg)["E"]
        self.assertEqual(got["data"], q)
        self.assertTrue(got["conflict_queue"])
        out = os.path.join(d, "combined.json")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = sp.main(["--config", cfg, "--out", out])
        self.assertEqual(rc, 0)
        rep = json.load(open(out, encoding="utf-8"))
        self.assertEqual(rep["scenarios"]["E"]["conflict_queue"]["stats"]["queue_n"], 1)

    def test_config_missing_data_errors(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "p.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(prows("a", [0.55, 0.3, 0.15], "refutes")) + "\n")
        cfg = os.path.join(d, "cfg.json")
        with open(cfg, "w", encoding="utf-8") as fh:
            json.dump({"scenarios": {"E": {"probs": "p.jsonl", "mode": "binary", "conflict_queue": True}}}, fh)
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stdout(io.StringIO()):
                sp.main(["--config", cfg])


if __name__ == "__main__":
    unittest.main()
