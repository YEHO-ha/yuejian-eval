# -*- coding: utf-8 -*-
"""P9-01 regressions for the exact P8 failures plus independent edge cases."""
import json
import os
import shutil
import tempfile
import unittest

from agent.binary_projection import project
from agent.contracts import AgentError
from agent.planner import plan_conversation, plan_task
from test_agent_planner import _config


class P9RegressionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cfgpath = _config(self.tmp.name)
        cfg = json.load(open(cfgpath, encoding="utf-8"))
        cfg["models"]["g25"] = dict(cfg["models"]["m1"])
        cfg["models"]["g18b"] = dict(cfg["models"]["m2"])
        data = cfg["datasets"]["dev"]
        cfg["datasets"]["smoke12"] = data
        n03 = os.path.join(self.tmp.name, "data", "n03v2b.jsonl")
        shutil.copy(data, n03)
        cfg["datasets"]["n03v2b"] = n03
        with open(n03, "w", encoding="utf-8", newline="\n") as fh:
            for i, label in enumerate(("supports", "refutes", "insufficient")):
                fh.write(json.dumps({"id": str(i), "claim": "c", "evidence": "e", "gold": label}) + "\n")
        with open(cfgpath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(cfg, fh, ensure_ascii=False)
        self.cfgpath = cfgpath
        os.environ["YJ_AGENT_CONFIG"] = cfgpath

    def tearDown(self):
        os.environ.pop("YJ_AGENT_CONFIG", None)
        self.tmp.cleanup()

    def test_compare_top_level_models_promoted_from_step(self):
        spec = plan_task("g25 和 g18b 在 smoke12 上谁更稳？", planner="rule")
        self.assertEqual(spec["task"], "compare")
        self.assertEqual([m["name"] for m in spec["models"]], ["g25", "g18b"])
        self.assertTrue(os.path.isabs(spec["models"][0]["path"]))
        self.assertTrue(spec["dataset"].endswith(".jsonl"))

    def test_compare_step_only_models_are_promoted_by_preflight_normalizer(self):
        from agent.plan_normalizer import normalize_task_spec
        raw = {"task": "compare", "models": None,
               "steps": [{"tool": "compare_models",
                          "params": {"models": [{"name": "g25", "path": "g25"},
                                                {"name": "g18b", "path": "g18b"}],
                                     "dataset": "smoke12"}}]}
        out = normalize_task_spec(raw, cfg=json.load(open(self.cfgpath, encoding="utf-8")))
        self.assertEqual([m["name"] for m in out["models"]], ["g25", "g18b"])
        self.assertEqual(out["dataset"], "smoke12")

    def test_compare_needs_two_distinct_models(self):
        with self.assertRaises(AgentError):
            plan_task("比较 g25 和 g25 在 smoke12 上", planner="rule")

    def test_binary_relation_plan_is_projected_externally(self):
        spec = plan_task("g25 在 n03v2b 上按 supports/refutes 二分类先跑一版", planner="rule")
        self.assertEqual(spec["labels"], ["supports", "refutes"])
        self.assertEqual(spec["label_projection"]["kind"], "binary")
        self.assertEqual(spec["label_projection"]["engine_labels"],
                         ["supports", "refutes", "insufficient"])

    def test_conversation_inherits_compare_models_and_overrides_dataset(self):
        spec = plan_conversation(["比较 g25 和 g18b 在 smoke12 的表现。",
                                  "换成 n03v2b 再比一次，模型不变。"], planner="rule")
        self.assertEqual(spec["task"], "compare")
        self.assertEqual([m["name"] for m in spec["models"]], ["g25", "g18b"])
        self.assertTrue(spec["dataset"].endswith("n03v2b.jsonl"))

    def test_conversation_inherits_model_dataset_and_changes_labels(self):
        spec = plan_conversation(["用 g18b 跑 n03v2b 三态。",
                                  "改成二分类，只保留 supports/refutes。"], planner="rule")
        self.assertEqual(spec["task"], "relation_eval")
        self.assertEqual(spec["model_id"], "g18b")
        self.assertTrue(spec["dataset"].endswith("n03v2b.jsonl"))
        self.assertEqual(spec["labels"], ["supports", "refutes"])

    def test_binary_projection_excludes_insufficient_and_counts_it(self):
        root = self.tmp.name
        data = os.path.join(root, "proj_data.jsonl")
        preds = os.path.join(root, "proj_preds.jsonl")
        with open(data, "w", encoding="utf-8", newline="\n") as fh:
            for i, label in enumerate(("supports", "refutes", "insufficient")):
                fh.write(json.dumps({"id": str(i), "gold": label}) + "\n")
        with open(preds, "w", encoding="utf-8", newline="\n") as fh:
            for i, scores in enumerate(([0.8, 0.1, 0.1], [0.1, 0.8, 0.1], [0.1, 0.1, 0.8])):
                fh.write(json.dumps({"id": str(i), "status": "completed", "scores": scores}) + "\n")
        out = project(data, preds, output_path=os.path.join(root, "projection.json"))
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["total_binary"], 2)
        self.assertEqual(out["excluded_insufficient"], 1)
        self.assertEqual(out["accuracy"], 1.0)

    def test_binary_projection_blocks_without_scores(self):
        root = self.tmp.name
        data = os.path.join(root, "pdata2.jsonl")
        preds = os.path.join(root, "ppreds2.jsonl")
        with open(data, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"id": "1", "gold": "supports"}) + "\n")
        with open(preds, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"id": "1", "status": "completed"}) + "\n")
        out = project(data, preds)
        self.assertEqual(out["status"], "blocked")

    def test_missing_dataset_is_not_invented_for_relation(self):
        with self.assertRaises(AgentError):
            plan_task("用 g25 做三态评测", planner="rule")

    def test_ragtruth_numeric_gold_is_normalized_before_diagnostics(self):
        from agent.p9_diagnostics import diagnose_ragtruth
        here = os.path.dirname(os.path.abspath(__file__))
        out = diagnose_ragtruth(here)
        self.assertEqual(out["status"], "PASS")
        cls = out["findings"]["classification"]
        self.assertGreaterEqual(cls["accuracy"], 0.8)
        self.assertEqual(cls["n"], 50)
        self.assertTrue(out["findings"]["trace"]["example_ids"])

    def test_all_ten_p8_failed_tasks_plan_without_inventing(self):
        import json as _json
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "agent", "benchmarks", "P8_CHALLENGE_100.json"),
                  encoding="utf-8-sig") as fh:
            tasks = {t["id"]: t for t in _json.load(fh)}
        ids = ["P8A03", "P8A07", "P8B03", "P8B07", "P8C03", "P8C04",
               "P8D01", "P8D02", "P8D03", "P8D04"]
        for tid in ids:
            task = tasks[tid]
            if task.get("turns"):
                plan = plan_conversation(task["turns"], planner="rule")
            else:
                plan = plan_task(task["text"], planner="rule")
            self.assertEqual(plan["task"], task["expected"]["task"], tid)
            first = (plan.get("steps") or [{}])[0].get("params") or {}
            if task["expected"]["task"] == "compare":
                self.assertGreaterEqual(len(plan.get("models") or []), 2, tid)
            else:
                self.assertEqual(first.get("model_id"), task["expected"]["params"]["model_id"], tid)
                self.assertTrue(first.get("dataset"), tid)


if __name__ == "__main__":
    unittest.main()
