import json
import os
import threading
import unittest
import urllib.request

from agent import studio_server as ss
from agent.studio_ui import STUDIO_HTML


class StudioP8Test(unittest.TestCase):
    def test_all_required_pages_exist_and_theme(self):
        for page in ("home", "agent", "datasets", "models", "plan", "running",
                     "results", "compare", "errors", "memory", "export", "settings"):
            self.assertIn('id="page-%s"' % page, STUDIO_HTML, page)
        self.assertIn("toggleTheme", STUDIO_HTML)
        self.assertIn("/api/agent/datasets", STUDIO_HTML)
        self.assertIn("/api/agent/models", STUDIO_HTML)
        self.assertIn("/api/agent/memory", STUDIO_HTML)

    def test_config_store_ui_helpers_do_not_accept_outside_roots(self):
        from agent.config_store import save_dataset
        with self.assertRaises(Exception):
            save_dataset("x", "C:/definitely/missing.jsonl", cfg={"data_roots": []})


if __name__ == "__main__":
    unittest.main()
