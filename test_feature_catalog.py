# -*- coding: utf-8 -*-
"""P13-01: feature catalog and three-entry home contracts."""
import json
import os
import unittest

from agent import feature_catalog
from agent.studio_ui import STUDIO_HTML


class FeatureCatalogTest(unittest.TestCase):
    def test_catalog_covers_every_agent_and_tool_file(self):
        result = feature_catalog.audit()
        self.assertTrue(result["ok"], result["errors"])
        self.assertGreaterEqual(result["n_files"], 180)
        self.assertEqual(result["n_entries"], result["n_files"])

    def test_categories_and_statuses_are_valid(self):
        data = feature_catalog.build_catalog()
        for entry in data["entries"]:
            self.assertIn(entry["category"], feature_catalog.VALID_CATEGORIES, entry["path"])
            self.assertIn(entry["status"], feature_catalog.VALID_STATUSES, entry["path"])

    def test_static_catalog_matches_generated_inventory(self):
        self.assertTrue(feature_catalog.CATALOG_JSON.is_file())
        static = feature_catalog.load_catalog()
        generated = feature_catalog.build_catalog()
        self.assertEqual(len(static["entries"]), len(generated["entries"]))
        self.assertEqual({e["path"] for e in static["entries"]},
                         {e["path"] for e in generated["entries"]})

    def test_three_product_entries_and_professional_tools_exist(self):
        for token in ("模型诊断", "数据诊断", "可靠性评测"):
            self.assertIn(token, STUDIO_HTML)
        self.assertIn("openProductMode('model_diagnosis')", STUDIO_HTML)
        self.assertIn("openProductMode('data_diagnosis')", STUDIO_HTML)
        self.assertIn("openProductMode('reliability')", STUDIO_HTML)
        for token in ("工业图像异常检测", "点云匹配", "校准/服务管线"):
            self.assertIn(token, STUDIO_HTML)


if __name__ == "__main__":
    unittest.main()
