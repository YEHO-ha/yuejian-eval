# -*- coding: utf-8 -*-
"""P9-02 tests for structured planning, context and the independent challenge."""
import hashlib
import json
import os
import shutil
import tempfile
import unittest

from agent.benchmarks import run_p9_bench
from agent.contracts import AgentError
from agent.plan_schema import build_intent, missing_required, validate_intent
from agent.planner import plan_conversation, plan_task
from agent.task_graph import validate_graph
from test_agent_planner import _config


class P9PlannerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cfgpath = _config(self.tmp.name)
        cfg = json.load(open(cfgpath, encoding="utf-8"))
        cfg["models"]["g25"] = dict(cfg["models"]["m1"])
        cfg["models"]["g18b"] = dict(cfg["models"]["m2"])
        d = cfg["datasets"]["dev"]
        for name in ("smoke12", "n03v2b"):
            path = os.path.join(self.tmp.name, "data", name + ".jsonl")
            shutil.copy(d, path)
            cfg["datasets"][name] = path
        with open(cfgpath, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(cfg, fh, ensure_ascii=False)
        self.cfgpath = cfgpath
        self.cfg = cfg
        os.environ["YJ_AGENT_CONFIG"] = cfgpath

    def tearDown(self):
        os.environ.pop("YJ_AGENT_CONFIG", None)
        self.tmp.cleanup()

    def test_structured_intent_and_graph_are_attached(self):
        plan = plan_task("用 g25 在 smoke12 做三态评测", planner="rule")
        self.assertEqual(plan["plan_schema_version"], "0.6.0")
        self.assertEqual(plan["structured_intent"]["task"], "relation_eval")
        self.assertEqual(plan["task_graph"]["nodes"][0]["tool"], "relation_eval")
        self.assertTrue(validate_graph(plan["task_graph"])["ok"])

    def test_missing_required_is_explicit(self):
        intent = build_intent({"task": "compare", "models": [{"name": "g25"}], "dataset": "smoke12"})
        self.assertIn("two_models", intent["missing_fields"])
        with self.assertRaises(AgentError):
            validate_intent(intent)

    def test_context_followup_and_graph(self):
        plan = plan_conversation(["用 g18b 跑 n03v2b 三态。",
                                  "改成二分类，只保留 supports/refutes。"], planner="rule")
        self.assertEqual(plan["model_id"], "g18b")
        self.assertTrue(plan["dataset"].endswith("n03v2b.jsonl"))
        self.assertEqual(plan["labels"], ["supports", "refutes"])
        self.assertTrue(validate_graph(plan["task_graph"])["ok"])

    def test_context_compare_keeps_model_order(self):
        plan = plan_conversation(["比较 g18b 和 g25 在 n03v2b。",
                                  "换成 smoke12，模型不变。"], planner="rule")
        self.assertEqual([m["name"] for m in plan["models"]], ["g18b", "g25"])
        self.assertTrue(plan["dataset"].endswith("smoke12.jsonl"))

    def test_p9_challenge_hash_and_size(self):
        tasks = run_p9_bench.load_challenge()
        self.assertEqual(len(tasks), 120)
        self.assertEqual(len([t for t in tasks if t["category"] in ("A_simple_relation", "B_simple_multilingual")]), 40)
        self.assertEqual(len([t for t in tasks if t["category"] in ("D_compare", "H_complex")]), 30)
        sha = hashlib.sha256(open(run_p9_bench.CHALLENGE, "rb").read()).hexdigest()
        self.assertTrue(open(run_p9_bench.SHA_FILE, encoding="utf-8").read().startswith(sha))

    def test_rule_challenge_simple_and_complex_thresholds(self):
        out = os.path.join(self.tmp.name, "p9_rule.json")
        rc = run_p9_bench.main(["--planner", "rule", "--config", self.cfgpath, "--out", out])
        self.assertEqual(rc, 0)
        data = json.load(open(out, encoding="utf-8"))
        self.assertGreaterEqual(data["simple_rate"], 0.90)
        self.assertGreaterEqual(data["complex_rate"], 0.60)
        self.assertEqual(data["n_tasks"], 120)


if __name__ == "__main__":
    unittest.main()
