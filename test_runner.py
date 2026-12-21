"""A4 runner tests: retry, resume, cancel, budget/auth stop, reconciliation. Run: python -m unittest test_runner."""
import os
import json
import tempfile
import threading
import unittest

import yuejian_eval as y
from runner import Runner
from safety import Budget, BudgetExceeded


def make_samples(n):
    rows = {}
    for i in range(n):
        sid = "s%d" % i
        rows[sid] = {"id": sid, "question": "q%d" % i, "answer": "answer %d" % i,
                     "group_id": "g%d" % i, "lang": "zh", "evidence": [],
                     "reference": {"relation": "insufficient", "evidence_ids": [], "spans": []}}
    return rows


def insufficient():
    return {"status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []}


class Counting:
    def __init__(self, fn):
        self.fn = fn
        self.calls = 0

    def predict(self, sample):
        self.calls += 1
        return self.fn(sample, self.calls)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(lambda: [os.remove(os.path.join(self.dir, f)) for f in os.listdir(self.dir)])

    def ckpt(self, name="cp.json"):
        return os.path.join(self.dir, name)

    def test_basic_run(self):
        samples = make_samples(3)
        summary = Runner(Counting(lambda s, n: insufficient()), self.ckpt(), {"v": 1}).run(samples)
        self.assertEqual(summary["status"], {"completed": 3})
        self.assertTrue(summary["reconciled"])
        self.assertEqual(summary["dispatch"], 3)

    def test_resume_skips_completed_and_retries_failed(self):
        samples = make_samples(3)
        first = Counting(lambda s, n: insufficient() if n != 2
                         else {"status": "failed", "reason": "network_error"})
        Runner(first, self.ckpt(), {"v": 1}).run(samples)
        second = Counting(lambda s, n: insufficient())
        summary = Runner(second, self.ckpt(), {"v": 1}).run(samples)
        self.assertEqual(second.calls, 1)  # only the failed row is retried
        self.assertEqual(summary["status"], {"completed": 3})

    def test_fingerprint_mismatch_reruns(self):
        samples = make_samples(2)
        first = Counting(lambda s, n: insufficient())
        Runner(first, self.ckpt(), {"v": 1}).run(samples)
        second = Counting(lambda s, n: insufficient())
        Runner(second, self.ckpt(), {"v": 2}).run(samples)
        self.assertEqual(second.calls, 2)  # new config -> full rerun

    def test_auth_stop(self):
        samples = make_samples(4)
        summary = Runner(Counting(lambda s, n: {"status": "failed", "reason": "http_401"}),
                         self.ckpt(), {"v": 1}).run(samples)
        self.assertTrue(summary["aborted"])
        self.assertEqual(summary["abort_reason"], "http_401")
        self.assertEqual(summary["dispatch"], 0)
        self.assertEqual(summary["status"].get("missing"), 4)

    def test_budget_stop(self):
        samples = make_samples(3)

        def fn(sample, n):
            if n == 1:
                return insufficient()
            raise BudgetExceeded("max_requests")

        summary = Runner(Counting(fn), self.ckpt(), {"v": 1}).run(samples)
        self.assertTrue(summary["aborted"])
        self.assertEqual(summary["abort_reason"], "budget_exceeded")
        self.assertEqual(summary["dispatch"], 1)
        self.assertEqual(summary["status"].get("completed"), 1)
        self.assertEqual(summary["status"].get("missing"), 2)

    def test_429_retry_then_success(self):
        samples = make_samples(1)

        def fn(sample, n):
            if n == 1:
                return {"status": "failed", "reason": "http_429"}
            return insufficient()

        summary = Runner(Counting(fn), self.ckpt(), {"v": 1}, max_attempts=3).run(samples)
        self.assertEqual(summary["items"]["s0"]["status"], "completed")
        self.assertEqual(summary["items"]["s0"]["attempt_count"], 2)

    def test_timeout_no_retry(self):
        samples = make_samples(1)
        summary = Runner(Counting(lambda s, n: {"status": "failed", "reason": "network_error"}),
                         self.ckpt(), {"v": 1}, max_attempts=3).run(samples)
        self.assertEqual(summary["items"]["s0"]["attempt_count"], 1)
        self.assertEqual(summary["items"]["s0"]["reason"], "network_error")

    def test_cancel_before_run(self):
        samples = make_samples(2)
        ev = threading.Event()
        ev.set()
        summary = Runner(Counting(lambda s, n: insufficient()), self.ckpt(), {"v": 1},
                         cancel=ev).run(samples)
        self.assertTrue(summary["aborted"])
        self.assertEqual(summary["abort_reason"], "cancelled")
        self.assertEqual(summary["dispatch"], 0)

    def test_checkpoint_is_valid_json(self):
        samples = make_samples(2)
        Runner(Counting(lambda s, n: insufficient()), self.ckpt(), {"v": 1}).run(samples)
        with open(self.ckpt(), encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertIn("items", data)
        self.assertEqual(len(data["items"]), 2)

    def test_reconciliation_200(self):
        samples = make_samples(200)
        summary = Runner(Counting(lambda s, n: insufficient() if n % 2 == 0
                                  else {"status": "failed", "reason": "http_400"}),
                         self.ckpt(), {"v": 1}).run(samples)
        self.assertEqual(sum(summary["status"].values()), 200)
        self.assertTrue(summary["reconciled"])


if __name__ == "__main__":
    unittest.main()
