# -*- coding: utf-8 -*-
"""P10 planner regressions: compare routing and frozen holdout integrity."""
import json
import os
import unittest

from agent.task_parser import _target_task, parse_task
from agent.planner import RulePlanner, _is_simple_request
from agent.benchmarks.build_p10_holdout import build


CFG = {
    "models": {
        "g25": {"path": "/tmp/g25", "task": "relation_eval"},
        "g18b": {"path": "/tmp/g18b", "task": "relation_eval"},
    },
    "datasets": {"smoke12": "/tmp/smoke12.jsonl", "n03v2b": "/tmp/n03v2b.jsonl"},
    "allowed_roots": ["/tmp"], "data_roots": ["/tmp"],
}


class P10PlannerTest(unittest.TestCase):
    def test_versus_and_comparison_are_compare(self):
        for text in (
            "g25 versus g18b on smoke12, same-row comparison.",
            "g18b versus g25 on n03v2b, same-row comparison.",
            "a comparison of g25 and g18b on smoke12",
        ):
            self.assertEqual(_target_task(text), "compare", text)

    def test_rule_compare_is_two_models(self):
        spec = RulePlanner().plan("g25 versus g18b on smoke12, same-row comparison.", CFG)
        self.assertEqual(spec["task"], "compare")
        self.assertEqual([m["name"] for m in spec["models"]], ["g25", "g18b"])
        self.assertEqual(os.path.splitext(os.path.basename(spec["dataset"]))[0], "smoke12")

    def test_p9_d13_d14_regression(self):
        for text, expected in (
            ("g25 versus g18b on smoke12, same-row comparison.", ["g25", "g18b"]),
            ("g18b versus g25 on n03v2b, same-row comparison.", ["g18b", "g25"]),
        ):
            spec = parse_task(text, CFG)
            self.assertEqual(spec["task"], "compare")
            self.assertEqual([m["name"] for m in spec["models"]], expected)

    def test_holdout_is_frozen_40(self):
        tasks = build()
        self.assertEqual(len(tasks), 40)
        self.assertEqual(len({t["id"] for t in tasks}), 40)
        self.assertEqual(sum(1 for t in tasks if t["category"] == "A_simple_relation"), 10)
        self.assertEqual(sum(1 for t in tasks if t["category"] == "D_compare"), 10)
        self.assertEqual(sum(1 for t in tasks if t["category"] == "C_context"), 10)
        self.assertEqual(sum(1 for t in tasks if t["category"] == "F_data_quality"), 10)

    def test_data_quality_words_do_not_force_llm(self):
        for text in (
            "检查 smoke12 的数据质量，看字段和缺失值。",
            "先做 n03v2b 的数据质量审计，再告诉我能不能用于评测。",
            "看一下 smoke12 的标签分布和缺失字段。",
        ):
            self.assertTrue(_is_simple_request(text), text)
            spec = RulePlanner().plan(text, CFG)
            self.assertEqual(spec["task"], "data_quality", text)
            self.assertEqual(
                os.path.splitext(os.path.basename(spec["dataset"]))[0],
                "smoke12" if "smoke12" in text else "n03v2b",
            )


if __name__ == "__main__":
    unittest.main()
