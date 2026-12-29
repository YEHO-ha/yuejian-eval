# -*- coding: utf-8 -*-
import hashlib
import json
import os
import tempfile
import unittest
from unittest import mock

from agent.config import load_config
from agent.contracts import AgentError
from agent.executor import FROZEN_ENGINE_SHA, plan_run, preflight, prepare_run_dir
from agent.model_registry import validate_model


def _sha(data):
    return hashlib.sha256(data).hexdigest()


class AgentSecurityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.model = os.path.join(self.root, "models", "m1")
        self.data = os.path.join(self.root, "data", "d.jsonl")
        os.makedirs(self.model)
        os.makedirs(os.path.dirname(self.data))
        with open(os.path.join(self.model, "model.safetensors"), "wb") as fh:
            fh.write(b"weight")
        with open(self.data, "w", encoding="utf-8", newline="\n") as fh:
            fh.write('{"id":"1","claim":"c","evidence":"e","gold":"supports"}\n')
        self.cfg = {
            "models": {"m1": {
                "path": self.model, "task": "relation_eval", "family": "m1",
                "weights": {"model.safetensors": _sha(b"weight")},
                "authorization": {"approved": True, "scope": "local_evaluation", "approved_by": "owner"},
            }},
            "datasets": {"dev": self.data},
            "allowed_roots": [self.root],
            "data_roots": [self.root],
            "runs_root": os.path.join(self.root, "runs"),
        }
        self.config_path = os.path.join(self.root, "local.json")
        with open(self.config_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(self.cfg, fh)
        os.environ["YJ_AGENT_CONFIG"] = self.config_path

    def tearDown(self):
        os.environ.pop("YJ_AGENT_CONFIG", None)
        self.tmp.cleanup()

    def test_valid_model_binding_checks_weights_and_auth(self):
        out = validate_model("m1", expected_task="relation_eval")
        self.assertEqual(out["alias"], "m1")
        self.assertEqual(out["weights"][0]["sha256"], _sha(b"weight"))

    def test_arbitrary_unregistered_path_is_rejected(self):
        with self.assertRaises(AgentError):
            validate_model(os.path.join(self.root, "not-configured"), expected_task="relation_eval")

    def test_task_mismatch_is_rejected(self):
        with self.assertRaises(AgentError):
            validate_model("m1", expected_task="span_eval")

    def test_weight_sha_mismatch_is_rejected(self):
        cfg = load_config()
        cfg["models"]["m1"]["weights"]["model.safetensors"] = "0" * 64
        with self.assertRaises(AgentError):
            validate_model("m1", expected_task="relation_eval", cfg=cfg)

    def test_missing_authorization_is_rejected(self):
        cfg = load_config()
        cfg["models"]["m1"].pop("authorization")
        with self.assertRaises(AgentError):
            validate_model("m1", expected_task="relation_eval", cfg=cfg)

    def test_run_dir_outside_root_is_rejected(self):
        cfg = load_config()
        with self.assertRaises(AgentError):
            prepare_run_dir(os.path.join(self.root, "elsewhere"), cfg)

    def test_model_id_only_spec_is_resolved_by_preflight(self):
        spec = {"task": "relation_eval", "model_id": "m1", "dataset": "dev",
                "labels": ["supports", "refutes", "insufficient"]}
        with mock.patch("agent.executor.engine_snapshot", return_value=dict(FROZEN_ENGINE_SHA)):
            out = preflight(spec, self.config_path)
        self.assertEqual(out["spec"]["model_path"], self.model)
        self.assertEqual(out["spec"]["dataset"], self.data)

    def test_compare_arbitrary_path_is_rejected(self):
        spec = {"task": "compare", "models": [{"name": "m", "path": os.path.join(self.root, "not-configured")}]}
        with mock.patch("agent.executor.engine_snapshot", return_value=dict(FROZEN_ENGINE_SHA)):
            with self.assertRaises(AgentError):
                preflight(spec, self.config_path)

    def test_engine_mismatch_blocks_planning(self):
        spec = {"task": "relation_eval", "model_id": "m1", "model_path": self.model,
                "dataset": self.data, "labels": ["supports", "refutes", "insufficient"]}
        with mock.patch("agent.executor.engine_snapshot", return_value={"yuejian_eval.py": "bad"}):
            with self.assertRaises(AgentError):
                plan_run(spec, os.path.join(self.root, "runs", "r1"))

    def test_symlink_escape_is_rejected_when_supported(self):
        outside = os.path.join(self.root, "outside")
        os.makedirs(outside)
        with open(os.path.join(outside, "model.safetensors"), "wb") as fh:
            fh.write(b"outside")
        link = os.path.join(self.root, "linkmodel")
        try:
            os.symlink(outside, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlink unavailable")
        cfg = load_config()
        cfg["models"]["m1"]["path"] = link
        cfg["models"]["m1"]["weights"] = {"model.safetensors": _sha(b"outside")}
        with self.assertRaises(AgentError):
            validate_model("m1", expected_task="relation_eval", cfg=cfg)


if __name__ == "__main__":
    unittest.main()
