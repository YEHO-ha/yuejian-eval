"""A4 batch runner: retry classification, atomic checkpoint, resume, cancel, N-reconciliation.

Sequential by default (max_workers=1) for determinism and safe shared budget.
"""
import argparse
import json
import os
import sys
import tempfile

import yuejian_eval as y
from safety import Budget, BudgetExceeded, PolicyError

TERMINAL_OK = ("completed", "abstained", "partial")
RETRYABLE = ("http_429",)


class _Abort(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class Runner:
    def __init__(self, adapter, checkpoint_path, run_config, budget=None,
                 max_attempts=3, cancel=None, resume=True):
        self.adapter = adapter
        self.checkpoint_path = checkpoint_path
        self.run_config = run_config or {}
        self.budget = budget if budget is not None else getattr(adapter, "budget", None)
        self.max_attempts = max_attempts
        self.cancel = cancel
        self.resume = resume
        try:
            caps = self.adapter.capabilities() or {}
        except Exception:
            caps = {}
        self._require_citation = caps.get("citation", True)

    def _load_checkpoint(self):
        if not (self.resume and os.path.exists(self.checkpoint_path)):
            return None
        try:
            with open(self.checkpoint_path, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return None

    def _save_checkpoint(self, state):
        directory = os.path.dirname(os.path.abspath(self.checkpoint_path)) or "."
        fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(state, fh, ensure_ascii=False)
            os.replace(tmp, self.checkpoint_path)  # atomic on same filesystem
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def _dispatch(self, sample):
        inference = {k: sample[k] for k in ("question", "answer", "evidence", "lang")}
        attempt = 0
        while attempt < self.max_attempts:
            attempt += 1
            if self.cancel is not None and self.cancel.is_set():
                return {"status": "failed", "reason": "cancelled", "attempt_count": attempt}
            try:
                out = self.adapter.predict(dict(inference))
                if not isinstance(out, dict):
                    out = {"status": "failed", "reason": "bad_output_type"}
            except BudgetExceeded:
                raise _Abort("budget_exceeded")
            except PolicyError:
                raise _Abort("policy_error")
            except Exception as exc:  # noqa: BLE001 - provider error must not crash batch
                out = {"status": "failed", "reason": "exception:" + type(exc).__name__}
            status = out.get("status")
            reason = str(out.get("reason", ""))
            if status == "completed":
                try:
                    y.validate_output(out, sample, require_citation=self._require_citation)
                except ValueError as exc:
                    out = {"status": "failed", "reason": "invalid_output:" + str(exc)}
                    status, reason = "failed", out["reason"]
            if status in TERMINAL_OK:
                out["attempt_count"] = attempt
                return out
            if reason in ("http_401", "http_403"):
                raise _Abort(reason)
            if reason in RETRYABLE and attempt < self.max_attempts:
                continue
            out["attempt_count"] = attempt
            return out
        return {"status": "failed", "reason": "max_attempts", "attempt_count": self.max_attempts}

    def run(self, samples):
        fp = y.fingerprint(samples, config=self.run_config)
        state = {"fingerprint": fp, "items": {}, "aborted": False, "abort_reason": None}
        existing = self._load_checkpoint()
        if existing and existing.get("fingerprint") == fp:
            state["items"] = dict(existing.get("items", {}))
        try:
            for sid, sample in samples.items():
                done = state["items"].get(sid)
                if done and done.get("status") in TERMINAL_OK:
                    continue  # resume: skip already-finished rows
                if self.cancel is not None and self.cancel.is_set():
                    state["aborted"] = True
                    state["abort_reason"] = "cancelled"
                    break
                out = self._dispatch(sample)
                state["items"][sid] = out
                self._save_checkpoint(state)
        except _Abort as abort:
            state["aborted"] = True
            state["abort_reason"] = abort.reason
        self._save_checkpoint(state)
        return self._summary(samples, state)

    def _summary(self, samples, state):
        counts = {}
        for sid in samples:
            status = state["items"].get(sid, {}).get("status", "missing")
            counts[status] = counts.get(status, 0) + 1
        total = len(samples)
        reconciled = sum(counts.values()) == total
        budget = None
        if self.budget is not None:
            budget = {"requests": self.budget.requests,
                      "input_tokens": self.budget.input_tokens,
                      "output_tokens": self.budget.output_tokens,
                      "cost": self.budget.cost}
        return {"fingerprint": state["fingerprint"], "total": total,
                "dispatch": len(state["items"]), "status": counts,
                "reconciled": reconciled, "aborted": state["aborted"],
                "abort_reason": state["abort_reason"], "budget": budget,
                "items": state["items"]}


def main(argv=None):
    p = argparse.ArgumentParser(prog="yuejian-run",
                                description="Run an adapter over samples with checkpointed resume.")
    p.add_argument("samples")
    p.add_argument("--out", required=True, help="write predictions JSONL here")
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--mock-mode", default="insufficient_all")
    p.add_argument("--max-attempts", type=int, default=3)
    p.add_argument("--max-requests", type=int, default=None)
    p.add_argument("--plan", action="store_true")
    args = p.parse_args(argv)

    samples = y.load(args.samples)
    config = {"adapter": "openai-compatible-runner", "model": "mock",
              "mock_mode": args.mock_mode, "max_attempts": args.max_attempts,
              "budget_max_requests": args.max_requests}
    if args.plan:
        print(json.dumps({"plan": y.fingerprint(samples, config=config),
                          "n": len(samples)}, indent=2))
        return 0

    from adapters import OpenAICompatibleAdapter
    from mock_server import start
    from safety import NetworkPolicy

    server, thread, base = start(args.mock_mode)
    try:
        adapter = OpenAICompatibleAdapter(
            base, "mock", policy=NetworkPolicy(allow_http_loopback_mock=True),
            budget=Budget(max_requests=args.max_requests), max_output_tokens=64)
        summary = Runner(adapter, args.checkpoint, config, max_attempts=args.max_attempts).run(samples)
    finally:
        server.shutdown()
        thread.join(2)
        server.server_close()

    with open(args.out, "w", encoding="utf-8") as fh:
        for sid, out in summary["items"].items():
            row = {"id": sid, **out}
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    printable = {k: v for k, v in summary.items() if k != "items"}
    print(json.dumps(printable, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
