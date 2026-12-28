# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest
from unittest import mock

from agent.executor import FROZEN_ENGINE_SHA, plan_run


def _write_config(root):
    model = os.path.join(root, "models", "g330_45_s17")
    data = os.path.join(root, "data", "nat_tristate_dev2_strat240.jsonl")
    runs = os.path.join(root, "runs")
    os.makedirs(model)
    os.makedirs(os.path.dirname(data))
    os.makedirs(runs)
    with open(os.path.join(model, "model.safetensors"), "wb") as fh:
        fh.write(b"dummy-weight")
    with open(data, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"id": "1", "claim": "x", "evidence": "y", "gold": "supports"}) + "\n")
    cfg = {
        "models": {
            "g330": {
                "path": model, "task": "relation_eval", "family": "g330",
                "weights": {"model.safetensors": __import__("hashlib").sha256(b"dummy-weight").hexdigest()},
                "authorization": {"approved": True, "scope": "local_evaluation", "approved_by": "owner"},
            }
        },
        "datasets": {"dev2": data},
        "allowed_roots": [root],
        "data_roots": [root],
        "runs_root": runs,
    }
    path = os.path.join(root, "local.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh, ensure_ascii=False)
    return path, model, data


class AgentExecutorTest(unittest.TestCase):
    def test_plan_is_non_executing_and_records_commands(self):
        with tempfile.TemporaryDirectory() as d:
            cfg, model, data = _write_config(d)
            os.environ["YJ_AGENT_CONFIG"] = cfg
            spec = {"task": "relation_eval", "model_id": "g330",
                    "model_path": model, "dataset": data,
                    "labels": ["supports", "refutes", "insufficient"], "device": "cuda"}
            try:
                with mock.patch("agent.executor.engine_snapshot", return_value=dict(FROZEN_ENGINE_SHA)):
                    rec = plan_run(spec, os.path.join(d, "runs", "run1"))
                self.assertEqual(rec["status"], "planned")
                self.assertIn("yuejian_eval.py", " ".join(rec["command"]))
                self.assertTrue(os.path.isfile(os.path.join(d, "runs", "run1", "run.json")))
                self.assertEqual(rec["engine_sha_before"], FROZEN_ENGINE_SHA)
                self.assertEqual(rec["security"]["model"]["alias"], "g330")
            finally:
                os.environ.pop("YJ_AGENT_CONFIG", None)


if __name__ == "__main__":
    unittest.main()
