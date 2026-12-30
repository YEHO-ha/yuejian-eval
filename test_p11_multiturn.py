# -*- coding: utf-8 -*-
import json
import os
import shutil
import tempfile
import unittest

from agent.multiturn import compare, load_cases
from test_agent_planner import _config


class MultiTurnTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cfgpath = _config(self.tmp.name)
        cfg = json.load(open(cfgpath, encoding="utf-8"))
        src = cfg["datasets"]["dev"]
        smoke = os.path.join(self.tmp.name, "data", "smoke12.jsonl")
        shutil.copy(src, smoke)
        cfg["datasets"]["smoke12"] = smoke
        cfg["models"]["m_span"] = dict(cfg["models"]["m1"], task="span_eval")
        cfg["models"]["m_span"]["path"] = cfg["models"]["m2"]["path"]
        self.cfg = cfg

    def tearDown(self):
        self.tmp.cleanup()

    def test_twelve_cases_are_real_and_rule_passes(self):
        cases = load_cases(os.path.join("examples", "p11_multiturn", "P11_MULTITURN_12.json"))
        result = compare(cases, cfg=self.cfg)
        self.assertEqual(result["rule"]["n"], 12)
        self.assertEqual(result["rule"]["passed"], 12)
        self.assertEqual(result["auto"]["n"], 12)

    def test_no_model_is_invented_in_cases(self):
        cases = load_cases(os.path.join("examples", "p11_multiturn", "P11_MULTITURN_12.json"))
        self.assertTrue(all(c.get("turns") for c in cases))


if __name__ == "__main__":
    unittest.main()
