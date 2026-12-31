# -*- coding: utf-8 -*-
"""P7 tests: inventory, frozen task suite, graph state, failure and diagnostics."""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from agent import tool_inventory
from agent.failure import classify_failure, retry_decision
from agent.graph_runner import request_control, resume_graph, run_graph
from agent.research_diagnose import (error_by_category, false_alarm_miss_audit,
                                     span_boundary_audit)
from agent.task_graph import initial_state, validate_graph


class ToolInventoryTest(unittest.TestCase):
    def test_inventory_has_120_existing_and_9_agent_tools(self):
        data = tool_inventory.build_inventory()
        self.assertGreaterEqual(data["existing_tool_count"], 120)
        self.assertEqual(len(data["tools"]), data["existing_tool_count"])
        self.assertEqual(data["agent_tool_count"], 9)
        tool_inventory.validate_inventory(data)

    def test_selection_is_layered_and_small(self):
        got = tool_inventory.select_tools("用 g25 在 smoke12 上做三态评测并诊断", "relation_eval", 5)
        self.assertLessEqual(len(got), 5)
        self.assertEqual(got[0]["tool_id"], "relation_eval")
        self.assertTrue(all(x["callable_by_agent"] for x in got))

    def test_unapproved_ninety_not_callable(self):
        data = tool_inventory.load_inventory()
        self.assertTrue(all(not x["callable_by_agent"] for x in data["tools"]))
        with self.assertRaises(Exception):
            tool_inventory.assert_agent_tool("train_model")


class TaskSuiteTest(unittest.TestCase):
    def test_120_tasks_and_10_per_category(self):
        path = os.path.join(os.path.dirname(__file__), "agent", "benchmarks", "P7_TASKS_120.json")
        with open(path, encoding="utf-8-sig") as fh:
            tasks = json.load(fh)
        self.assertEqual(len(tasks), 120)
        counts = {}
        for task in tasks:
            counts[task["category"]] = counts.get(task["category"], 0) + 1
            self.assertEqual(len(task["id"]), 3)
            self.assertIn(task["expected"]["status"], ("plan", "clarify", "reject"))
        self.assertEqual(len(counts), 12)
        self.assertTrue(all(v == 10 for v in counts.values()))

    def test_ids_are_unique(self):
        path = os.path.join(os.path.dirname(__file__), "agent", "benchmarks", "P7_TASKS_120.json")
        with open(path, encoding="utf-8-sig") as fh:
            tasks = json.load(fh)
        ids = [t["id"] for t in tasks]
        self.assertEqual(len(ids), len(set(ids)))


class FailureTest(unittest.TestCase):
    def test_classes_and_retry(self):
        self.assertTrue(classify_failure(TimeoutError("timed out"))["retryable"])
        self.assertFalse(classify_failure(Exception("permission denied"))["retryable"])
        self.assertFalse(classify_failure(Exception("not allowed"))["retryable"])
        self.assertTrue(retry_decision({"retryable": True}, 1, 2)["retry"])
        self.assertFalse(retry_decision({"retryable": True}, 2, 2)["retry"])


class GraphRunnerTest(unittest.TestCase):
    def test_topo_and_cycle(self):
        self.assertEqual(validate_graph([{"id": "a"}, {"id": "b", "depends_on": ["a"]}])["order"], ["a", "b"])
        with self.assertRaises(Exception):
            validate_graph([{"id": "a", "depends_on": ["b"]}, {"id": "b", "depends_on": ["a"]}])

    def test_transient_retry_then_complete(self):
        graph = {"nodes": [{"id": "a"}, {"id": "b", "depends_on": ["a"]}], "max_attempts": 2}
        calls = {"a": 0, "b": 0}
        def runner(node):
            calls[node["id"]] += 1
            if node["id"] == "a" and calls[node["id"]] == 1:
                raise TimeoutError("timed out")
            return {"ok": True}
        with tempfile.TemporaryDirectory() as td:
            state = run_graph(graph, td, runner)
            self.assertEqual(state["status"], "completed")
            self.assertEqual(calls["a"], 2)
            self.assertEqual(calls["b"], 1)

    def test_terminal_failure_no_retry(self):
        calls = {"n": 0}
        def runner(node):
            calls["n"] += 1
            raise Exception("permission denied")
        with tempfile.TemporaryDirectory() as td:
            state = run_graph({"nodes": [{"id": "a"}], "max_attempts": 3}, td, runner)
            self.assertEqual(state["status"], "failed")
            self.assertEqual(calls["n"], 1)

    def test_pause_and_resume(self):
        with tempfile.TemporaryDirectory() as td:
            graph = {"nodes": [{"id": "a"}, {"id": "b", "depends_on": ["a"]}]}
            def runner(node):
                if node["id"] == "a":
                    request_control(os.path.join(td, "graph_state.json"), "pause")
                return {"ok": True}
            state = run_graph(graph, td, runner)
            self.assertEqual(state["status"], "paused")
            state = resume_graph(os.path.join(td, "graph_state.json"), lambda n: {"ok": True})
            self.assertEqual(state["status"], "completed")


class DiagnosticsTest(unittest.TestCase):
    def test_error_by_category(self):
        rows = [{"id": 1, "gold": "supports", "prediction": "refutes", "lang": "zh"},
                {"id": 2, "gold": "supports", "prediction": "supports", "lang": "zh"},
                {"id": 3, "gold": "refutes", "prediction": "supports", "lang": "en"}]
        got = error_by_category(rows, category_key="lang")
        self.assertEqual(got["categories"]["zh"]["n_errors"], 1)
        self.assertEqual(got["categories"]["en"]["n_errors"], 1)

    def test_false_alarm_and_miss(self):
        rows = [{"id": 1, "gold": 0, "prediction": 1},
                {"id": 2, "gold": 0, "prediction": 0},
                {"id": 3, "gold": 1, "prediction": 0},
                {"id": 4, "gold": None, "prediction": 0}]
        got = false_alarm_miss_audit(rows)
        self.assertEqual(got["n_normal"], 2)
        self.assertEqual(got["n_false_alarm"], 1)
        self.assertEqual(got["n_abnormal"], 1)
        self.assertEqual(got["n_miss"], 1)
        self.assertEqual(got["n_unscored_or_failed"], 1)

    def test_span_boundary_classes(self):
        rows = [{"id": 1, "gold_spans": [[0, 5]], "spans": [[0, 5]]},
                {"id": 2, "gold_spans": [[0, 5]], "spans": [[1, 5]]},
                {"id": 3, "gold_spans": [[0, 5]], "spans": [[0, 4]]},
                {"id": 4, "gold_spans": [[0, 5]], "spans": [[1, 4]]},
                {"id": 5, "gold_spans": [[0, 5]], "spans": [[10, 12]]}]
        got = span_boundary_audit(rows)
        self.assertEqual(got["classes"]["exact"], 1)
        self.assertEqual(got["classes"]["left_boundary_only"], 1)
        self.assertEqual(got["classes"]["right_boundary_only"], 1)
        self.assertEqual(got["classes"]["both_boundary_only"], 1)
        self.assertEqual(got["classes"]["disjoint"], 1)


if __name__ == "__main__":
    unittest.main()
