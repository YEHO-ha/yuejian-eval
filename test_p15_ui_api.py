# -*- coding: utf-8 -*-
"""P15 UI contract: 14 page ids, three primary entries, unified tokens, no light hardcodes."""
import re
import unittest

from agent.studio_ui import STUDIO_HTML


def _page_ids():
    return set(re.findall(r'id="page-([a-z]+)"', STUDIO_HTML))


class UiP15Test(unittest.TestCase):
    def test_fourteen_pages_preserved(self):
        expected = {"agent", "compare", "datasets", "errors", "export", "home", "memory",
                    "models", "plan", "plugins", "results", "running", "settings", "wizard"}
        self.assertEqual(_page_ids(), expected)

    def test_primary_entries_and_advanced_nav(self):
        self.assertIn("模型诊断", STUDIO_HTML)
        self.assertIn("数据治理", STUDIO_HTML)
        self.assertIn("可靠性评测", STUDIO_HTML)
        self.assertIn("高级功能", STUDIO_HTML)

    def test_p14_light_hardcodes_are_gone(self):
        self.assertNotIn("background:#fbfdff", STUDIO_HTML)
        self.assertNotIn("background:#fff", STUDIO_HTML)
        self.assertNotIn("color:#53657d", STUDIO_HTML)
        self.assertIn("--surface-raised", STUDIO_HTML)
        self.assertIn("--text-primary", STUDIO_HTML)

    def test_p15_data_governance_and_yuejian_cards(self):
        self.assertIn("p15DataIntro", STUDIO_HTML)
        self.assertIn("p15YueJianCard", STUDIO_HTML)
        self.assertIn("p15RowDetail", STUDIO_HTML)
        self.assertIn("scan_mode", STUDIO_HTML)
        self.assertIn("runYueJian15", STUDIO_HTML)
        self.assertIn("p15YjModel", STUDIO_HTML)


if __name__ == "__main__":
    unittest.main()
