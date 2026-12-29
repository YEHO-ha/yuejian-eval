# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest
from unittest import mock

from agent.contracts import AgentError
from agent.executor import execute
from agent.frozen import FROZEN_ENGINE_SHA
from agent.planner import (LLMPlanner, guard_request, plan_multi_models, plan_task,
                           validate_plan, validate_steps)


class StaticBackend:
    """Contract-only test transport: deliberately NOT a real LLM."""

    name = "static_contract"
    real = False

    def __init__(self, payload):
        self.payload = payload

    def status(self):
        return {"available": True, "verified": False, "kind": "llm",
                "status": "test_contract", "reason": "contract test only; not a real LLM"}

    def complete(self, prompt, timeout=None):
        return json.dumps(self.payload, ensure_ascii=False)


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
        self.assertTrue(all("budget" in s and "acceptance" in s and "permissions" in s
                            for s in plan["steps"]))

    def test_plan_contract_rejects_unauthorized_and_invalid_requests(self):
        for text in ("训练一个新模型", "删除这个数据集", "把结果发布到公开仓库"):
            with self.assertRaises(AgentError):
                guard_request(text)
        with self.assertRaises(AgentError):
            validate_plan({"task": "relation_eval", "steps": [
                {"id": "x", "tool": "shell", "depends_on": [], "budget": {"max_seconds": 1, "max_tool_calls": 1}}
            ]})
        with self.assertRaises(AgentError):
            validate_plan({"task": "relation_eval", "steps": [
                {"id": "x", "tool": "relation_eval", "depends_on": [],
                 "permissions": ["network"], "budget": {"max_seconds": 1, "max_tool_calls": 1}}
            ]})

    def test_compare_dataset_is_derived_from_step_params(self):
        cfg = json.load(open(os.environ["YJ_AGENT_CONFIG"], encoding="utf-8"))
        payload = {
            "task": "compare",
            "models": [{"name": "m1", "path": "m1"}, {"name": "m2", "path": "m2"}],
            "steps": [{"id": "compare", "tool": "compare_models", "depends_on": [],
                       "params": {"models": ["m1", "m2"], "dataset": "dev"}}],
        }
        out = validate_plan(payload, cfg)
        self.assertEqual(out["dataset"], "dev")
        self.assertEqual(out["models"][0]["name"], "m1")

    def test_llm_contract_multi_model_plan(self):
        cfg = json.load(open(os.environ["YJ_AGENT_CONFIG"], encoding="utf-8"))
        payload = {
            "task": "compare",
            "models": [{"name": "m1", "path": "m1"}, {"name": "m2", "path": "m2"}],
            "steps": [{"id": "compare", "tool": "compare_models", "depends_on": [],
                       "params": {"models": ["m1", "m2"]},
                       "permissions": ["read_only", "run_dir_write"],
                       "budget": {"max_seconds": 60, "max_tool_calls": 1},
                       "acceptance": {"require_exit_zero": True, "require_artifacts": ["compare.json"]}}],
            "reasoning_summary": "compare two configured models",
        }
        plan = LLMPlanner(cfg, backend=StaticBackend(payload)).plan("比较 m1 和 m2")
        self.assertEqual(plan["task"], "compare")
        self.assertFalse(plan["planner"]["llm_verified"])
        self.assertEqual(plan["planner"]["status"], "llm_contract_only")
        self.assertEqual(plan["steps"][0]["tool"], "compare_models")

    def test_llm_contract_data_quality_and_diagnosis(self):
        cfg = json.load(open(os.environ["YJ_AGENT_CONFIG"], encoding="utf-8"))
        dq = {"task": "data_quality", "dataset": "dev", "steps": [
            {"id": "dq", "tool": "inspect_dataset", "depends_on": [],
             "params": {"dataset": "dev"}, "permissions": ["read_only", "run_dir_write"],
             "budget": {"max_seconds": 30, "max_tool_calls": 1},
             "acceptance": {"require_exit_zero": True, "require_artifacts": ["data_quality.json"]}}]}
        plan = LLMPlanner(cfg, backend=StaticBackend(dq)).plan("检查 dev 数据质量")
        self.assertEqual(plan["task"], "data_quality")
        self.assertEqual(plan["data_quality"]["n_rows"], 2)
        diag = {"task": "diagnose", "report_path": os.path.join(self.tmp.name, "r.json"), "steps": [
            {"id": "diag", "tool": "diagnose", "depends_on": [],
             "params": {"report_path": "r.json"}, "permissions": ["read_only"],
             "budget": {"max_seconds": 30, "max_tool_calls": 1},
             "acceptance": {"require_exit_zero": True, "require_artifacts": ["diagnosis.json"]}}]}
        plan2 = LLMPlanner(cfg, backend=StaticBackend(diag)).plan("诊断结果")
        self.assertEqual(plan2["task"], "diagnose")

    def test_data_quality_is_really_executable(self):
        cfg_path = os.environ["YJ_AGENT_CONFIG"]
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        run_dir = os.path.join(self.tmp.name, "runs", "dq1")
        with mock.patch("agent.executor.engine_snapshot", return_value=dict(FROZEN_ENGINE_SHA)), \
                mock.patch("agent.executor.assert_frozen_engine", return_value=dict(FROZEN_ENGINE_SHA)):
            record = execute({"task": "data_quality", "dataset": cfg["datasets"]["dev"]},
                             run_dir, confirm=True, config_path=cfg_path)
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["metrics"]["n_rows"], 2)

    def test_replan_after_failure_keeps_metadata(self):
        from agent.planner import replan
        spec = {"task": "relation_eval", "dataset": "dev", "model_id": "m1"}
        out = replan(spec, {"status": "failed"})
        self.assertIn("inspect_model", [s["tool"] for s in out["steps"]])
        self.assertTrue(all("budget" in s for s in out["steps"]))

    def test_replan_selects_diagnosis_after_successful_eval(self):
        from agent.planner import replan
        spec = {"task": "relation_eval", "dataset": "dev", "model_id": "m1"}
        out = replan(spec, {"status": "completed", "metrics": {"macro_f1": 0.72}})
        tools = [s["tool"] for s in out["steps"]]
        self.assertIn("diagnose", tools)
        self.assertIn("data_label_audit", tools)
        self.assertTrue(all("acceptance" in s for s in out["steps"]))


if __name__ == "__main__":
    unittest.main()
