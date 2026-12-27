# -*- coding: utf-8 -*-
"""Tests for tools/local_checkpoint_backend.py — offline (heuristic) contract + graceful real-mode
error handling. The real GPU path is validated separately on the server (R_REAL_CKPT)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "local_checkpoint_backend.py")
ROWS = os.path.join(HERE, "examples", "local_checkpoint", "rows.jsonl")


def run(args):
    return subprocess.run([sys.executable, TOOL] + args, capture_output=True, text=True)


class TestLocalCheckpointBackend(unittest.TestCase):
    def test_selftest_passes(self):
        r = run(["--selftest"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SELFTEST PASS", r.stdout)

    def test_demo_emits_valid_contract(self):
        self.assertTrue(os.path.exists(ROWS), "missing demo rows: %s" % ROWS)
        out = os.path.join(tempfile.mkdtemp(), "preds.jsonl")
        r = run(["--demo", "--rows", ROWS, "--out", out])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(out, encoding="utf-8") as fh:
            rows = [json.loads(l) for l in fh if l.strip()]
        with open(ROWS, encoding="utf-8") as fh:
            n_in = sum(1 for l in fh if l.strip())
        self.assertEqual(len(rows), n_in)
        for p in rows:
            self.assertEqual(p["status"], "completed")
            self.assertIn(p["relation"], ("supports", "refutes", "insufficient"))
            # citation contract: evidence_ids present iff relation != insufficient
            self.assertEqual(bool(p["evidence_ids"]), p["relation"] != "insufficient")
            self.assertEqual(p["spans"], [])

    def test_heuristic_deterministic(self):
        sys.path.insert(0, HERE)
        from tools import local_checkpoint_backend as m
        a = m.classify_heuristic("X 成立", "证据反驳了它")
        b = m.classify_heuristic("X 成立", "证据反驳了它")
        self.assertEqual(a, b)
        self.assertEqual(a, "refutes")

    def test_real_mode_without_ckpt_fails_clearly(self):
        out = os.path.join(tempfile.mkdtemp(), "preds.jsonl")
        r = run(["--ckpt", os.path.join(tempfile.mkdtemp(), "nope"), "--rows", ROWS, "--out", out])
        self.assertNotEqual(r.returncode, 0)
        # clean, non-traceback error: friendly message, no Python traceback
        self.assertIn("ERROR:", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_malformed_rows_fails_cleanly(self):
        rows = os.path.join(tempfile.mkdtemp(), "bad.jsonl")
        with open(rows, "w", encoding="utf-8") as fh:
            fh.write('{"id":"x","claim":bad json}\n')
        out = os.path.join(tempfile.mkdtemp(), "preds.jsonl")
        r = run(["--demo", "--rows", rows, "--out", out])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("invalid JSON on line 1", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
