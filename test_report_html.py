import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import report_html  # noqa: E402


class ReportHtmlTest(unittest.TestCase):
    def _spec(self):
        return {
            "title": "T <test>",
            "subtitle": "controlled",
            "blocks": [
                {"type": "text", "title": "Note", "text": "a & b <tag>"},
                {"type": "table", "title": "Metrics", "columns": ["x", "y"], "rows": [[1, 0.5], [2, 0.9]]},
                {"type": "bars", "title": "Scores", "data": {"legal": 0.99, "remove": 1.0}, "max": 1.0},
            ],
        }

    def test_render_contains_blocks(self):
        html_text = report_html.render_report(self._spec())
        self.assertIn("<!doctype html>", html_text)
        self.assertIn("<table>", html_text)
        self.assertIn("<svg", html_text)
        self.assertIn("<rect", html_text)
        self.assertIn("Metrics", html_text)

    def test_escapes_html(self):
        html_text = report_html.render_report(self._spec())
        self.assertNotIn("<tag>", html_text)
        self.assertIn("&lt;tag&gt;", html_text)
        self.assertIn("&lt;test&gt;", html_text)

    def test_offline_no_network(self):
        html_text = report_html.render_report(self._spec())
        low = html_text.lower()
        for bad in ("http://", "https://", "<script", "src="):
            self.assertNotIn(bad, low)

    def test_write_and_cli(self):
        spec = self._spec()
        with tempfile.TemporaryDirectory() as d:
            sp = os.path.join(d, "spec.json")
            with open(sp, "w", encoding="utf-8") as fh:
                json.dump(spec, fh, ensure_ascii=False)
            out = os.path.join(d, "sub", "r.html")
            rc = report_html.main([sp, "--out", out])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(out))
            text = open(out, encoding="utf-8").read()
            self.assertIn("<!doctype html>", text)


if __name__ == "__main__":
    unittest.main()
