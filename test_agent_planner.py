# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from agent.contracts import AgentError
from agent.planner import LLMPlanner, plan_multi_models, plan_task, validate_steps


def _config(root):
    model = os.path.join(root, "models", "m1")
    model2 = os.path.join(root, "models", "m2")
    os.makedirs(model)
    os.makedirs(model2)
    data = os.path.join(root, "data", "d.jsonl")
    os.makedirs(os.path.dirname(data))
    with open(os.path.join(model, "model.safetensors"), "wb") as fh:
        fh.write(b"w")
    with open(os.path.join(model2, "model.safetensors"), "wb") as fh:
        fh.write(b"w2")
    with open(data, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"id": "1", "claim": "c", "evidence": "e", "gold": "supports"}) + "\n")
        fh.write(json.dumps({"id": "2", "claim": "c2", "evidence": "e2", "gold": "refutes"}) + "\n")
    cfg = {"models": {"m1": {"path": model, "task": "relation_eval", "family": "m1",
                              "weights": {"model.safetensors": "0" * 64},
                              "authorization": {"approved": True, "scope": "local_evaluation"}},
                       "m2": {"path": model2, "task": "relation_eval", "family": "m2",
                              "weights": {"model.safetensors": "0" * 64},
                              "authorization": {"approved": True, "scope": "local_evaluation"}}},
           "datasets": {"dev": data}, "allowed_roots": [root], "data_roots": [root],
           "runs_root": os.path.join(root, "runs")}
    path = os.path.join(root, "config.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(cfg, fh)
    return path


class AgentPlannerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["YJ_AGENT_CONFIG"] = _config(self.tmp.name)

    def tearDown(self):
        os.environ.pop("YJ_AGENT_CONFIG", None)
        self.tmp.cleanup()

    def test_rule_plan_is_explicitly_not_llm(self):
        spec = plan_task("用 m1 在 dev 上做三态评测", planner="rule")
        self.assertEqual(spec["planner"]["kind"], "rule")
        self.assertFalse(spec["planner"]["llm_verified"])
        self.assertEqual(spec["planner"]["status"], "offline_rule")
        self.assertTrue(validate_steps(spec["steps"]))
        self.assertEqual(spec["data_quality"]["n_rows"], 2)

    def test_auto_without_llm_falls_back_and_marks_unverified(self):
        spec = plan_task("用 m1 在 dev 上做三态评测", planner="auto")
        self.assertEqual(spec["planner"]["status"], "rule_fallback_unverified")
        self.assertFalse(spec["planner"]["llm_verified"])

    def test_explicit_llm_unavailable_does_not_fake_success(self):
        with self.assertRaises(AgentError):
            plan_task("用 m1 在 dev 上做三态评测", planner="llm")

    def test_step_cycle_is_rejected(self):
        with self.assertRaises(AgentError):
            validate_steps([{"id": "a", "depends_on": ["b"]}, {"id": "b", "depends_on": ["a"]}])

    def test_multi_model_plan_has_independent_subtasks(self):
        cfg_path = os.environ["YJ_AGENT_CONFIG"]
        import json as _json
        with open(cfg_path, encoding="utf-8") as fh:
            data_path = _json.load(fh)["datasets"]["dev"]
        plan = plan_multi_models("比较 m1 和 m2", ["m1", "m2"], data_path, "relation_eval")
        self.assertEqual(len(plan["subtasks"]), 2)
        self.assertEqual(len(plan["steps"]), 3)
        self.assertTrue(validate_steps(plan["steps"]))


if __name__ == "__main__":
    unittest.main()
