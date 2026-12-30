# -*- coding: utf-8 -*-
"""P9-07 tests for the task wizard, field mapping and Studio pages."""
import json
import os
import tempfile
import unittest

from agent.studio_ui import STUDIO_HTML
from agent.task_wizard import build_wizard
from test_agent_planner import _config


class P9WizardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        cfgpath = _config(self.tmp.name)
        cfg = json.load(open(cfgpath, encoding="utf-8"))
        cfg["models"]["g25"] = dict(cfg["models"]["m1"])
        self.cfg = cfg
        os.environ["YJ_AGENT_CONFIG"] = cfgpath
        self.cfgpath = cfgpath

    def tearDown(self):
        os.environ.pop("YJ_AGENT_CONFIG", None)
        self.tmp.cleanup()

    def test_wizard_maps_relation_fields_and_is_ready(self):
        out = build_wizard("dev", task="relation_eval", model_id="g25", cfg=self.cfg)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["status"], "ready")
        self.assertEqual(out["field_mapping"]["claim"], "claim")
        self.assertEqual(out["field_mapping"]["evidence"], "evidence")
        self.assertEqual(out["field_mapping"]["gold"], "gold")
        self.assertTrue(out["plan_preview"])

    def test_wizard_reports_missing_fields_without_inventing(self):
        path = os.path.join(self.tmp.name, "data", "odd.jsonl")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"id": "1", "question": "q"}) + "\n")
        cfg = dict(self.cfg)
        cfg["datasets"] = dict(cfg["datasets"], odd=path)
        out = build_wizard("odd", task="relation_eval", model_id="g25", cfg=cfg)
        self.assertFalse(out["ok"])
        self.assertIn("evidence", out["missing_fields"])
        self.assertIn("gold", out["missing_fields"])

    def test_wizard_data_quality_only_needs_dataset(self):
        out = build_wizard("dev", task="data_quality", cfg=self.cfg)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["missing_fields"], [])

    def test_studio_has_fourteen_pages_and_plugin_wizard(self):
        pages = ["home", "agent", "datasets", "models", "plan", "running", "results",
                 "compare", "errors", "memory", "export", "settings", "plugins", "wizard"]
        self.assertEqual(len(pages), 14)
        for page in pages:
            self.assertIn('id="page-%s"' % page, STUDIO_HTML, page)
        self.assertIn("/api/agent/plugins", STUDIO_HTML)
        self.assertIn("/api/agent/wizard", STUDIO_HTML)


if __name__ == "__main__":
    unittest.main()
