import os
import tempfile
import unittest

from agent.planner import planner_mode_status, plan_task
from agent.prompt_builder import build_cached_prompt, prompt_metrics


class PlanModesTest(unittest.TestCase):
    def test_rule_mode_is_explicit(self):
        s = planner_mode_status("rule")
        self.assertTrue(s["available"])
        self.assertFalse(s["verified"])
        self.assertEqual(s["status"], "offline_rule")

    def test_compatible_api_without_authorization_is_blocked(self):
        s = planner_mode_status("compatible_api", cfg={"llm": {
            "transport": "openai_compatible", "endpoint": "https://example.invalid"}})
        self.assertFalse(s["available"])
        self.assertEqual(s["status"], "blocked")
        self.assertIn("authorized", s["reason"])

    def test_local_llm_without_local_transport_is_blocked(self):
        s = planner_mode_status("local_llm", cfg={"llm": {
            "transport": "openai_compatible", "endpoint": "https://example.invalid"}})
        self.assertFalse(s["available"])
        self.assertIn("local", s["reason"])

    def test_prompt_cache_is_bounded_and_reuses_static_part(self):
        cfg = {"models": {"m1": {}}, "datasets": {"d1": ""}}
        a = build_cached_prompt("same request", cfg)
        b = build_cached_prompt("same request", cfg)
        self.assertEqual(a, b)
        info = prompt_metrics("same request", cfg)
        self.assertGreaterEqual(info["cache_hit"], 1)
        self.assertGreater(info["prompt_chars"], 0)


if __name__ == "__main__":
    unittest.main()
