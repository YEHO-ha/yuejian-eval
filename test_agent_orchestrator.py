# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest
from unittest import mock

from agent.contracts import AgentError
from agent.orchestrator import run_pipeline


def _config(root):
    model = os.path.join(root, "models", "m1")
    data = os.path.join(root, "data", "d.jsonl")
    os.makedirs(model)
    os.makedirs(os.path.dirname(data))
    with open(os.path.join(model, "model.safetensors"), "wb") as fh:
        fh.write(b"w")
    with open(data, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('{"id":"1"}\n')
    cfg = {"models": {"m1": {"path": model, "task": "relation_eval", "family": "m1",
                              "weights": {"model.safetensors": "0" * 64},
                              "authorization": {"approved": True, "scope": "local_evaluation"}}},
           "datasets": {"dev": data}, "allowed_roots": [root], "data_roots": [root],
           "runs_root": os.path.join(root, "runs")}
    path = os.path.join(root, "config.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh)
    return path, data


class AgentOrchestratorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg, self.data = _config(self.tmp.name)
        os.environ["YJ_AGENT_CONFIG"] = self.cfg
        self.spec = {"task": "relation_eval", "model_id": "m1",
                     "model_path": os.path.join(self.tmp.name, "models", "m1"),
                     "dataset": self.data, "labels": ["supports", "refutes", "insufficient"]}

    def tearDown(self):
        os.environ.pop("YJ_AGENT_CONFIG", None)
        self.tmp.cleanup()

    def test_completed_pipeline_runs_all_steps(self):
        run_dir = os.path.join(self.tmp.name, "runs", "p1")
        fake_run = {"status": "completed", "exit_code": 0, "run_id": "r", "run_dir": os.path.join(run_dir, "eval"),
                    "raw": {"report": os.path.join(run_dir, "eval", "report.json")},
                    "metrics": {"total": 1}}
        with mock.patch("agent.orchestrator.preflight", return_value={"spec": self.spec, "security": {}, "engine_sha": {}}), \
             mock.patch("agent.orchestrator.execute", return_value=fake_run), \
             mock.patch("agent.orchestrator._diagnose", return_value={"n_errors": 0}), \
             mock.patch("agent.orchestrator.write_report"), \
             mock.patch("agent.orchestrator.build_acceptance", return_value={"ok": True}):
            state = run_pipeline(self.spec, run_dir, confirm=True)
        self.assertEqual(state["status"], "completed")
        self.assertEqual([s["name"] for s in state["steps"]],
                         ["preflight", "eval", "diagnose", "report", "acceptance"])

    def test_failed_eval_stops_without_fake_success(self):
        run_dir = os.path.join(self.tmp.name, "runs", "p2")
        with mock.patch("agent.orchestrator.preflight", return_value={"spec": self.spec, "security": {}, "engine_sha": {}}), \
             mock.patch("agent.orchestrator.execute", return_value={"status": "failed", "exit_code": 1, "error": "boom"}):
            state = run_pipeline(self.spec, run_dir, confirm=True, max_attempts=2)
        self.assertEqual(state["status"], "failed")
        self.assertEqual(sum(1 for s in state["steps"] if s["name"] == "eval" and s["status"] == "failed"), 2)

    def test_pipeline_requires_confirmation(self):
        with self.assertRaises(AgentError):
            run_pipeline(self.spec, os.path.join(self.tmp.name, "runs", "p3"), confirm=False)


if __name__ == "__main__":
    unittest.main()
