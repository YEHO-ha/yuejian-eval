"""Real-browser test for the Studio workbench: render the generated single-file Studio in a real
Chromium (headless Chrome/Edge `--dump-dom`) and assert the page's own JS actually ran — KPIs, sample
cards, and the sanitized export JSON are populated, with no network references.

This is the "does the browser UI really work when opened" check that string-presence and Node-shim tests
cannot fully give: the actual engine parses the HTML, executes the inline script on load, and we read the
resulting DOM. No third-party packages; uses an installed Chrome/Edge. Skips when none is found.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

BROWSERS = [
    os.environ.get("YUEJIAN_BROWSER"),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def _browser():
    for b in BROWSERS:
        if b and os.path.exists(b):
            return b
    return None


class StudioBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.browser = _browser()
        if not cls.browser:
            raise unittest.SkipTest("no Chrome/Edge found")
        os.environ.setdefault("YUEJIAN_EXAMPLES", os.path.join(HERE, "examples"))
        import studio_workbench as sw
        cls.td = tempfile.mkdtemp()
        cls.html_path = os.path.join(cls.td, "studio.html")
        sw.build_html(sw.build_payload(), cls.html_path)
        uri = "file:///" + cls.html_path.replace("\\", "/")
        ud = os.path.join(cls.td, "ud")
        try:
            p = subprocess.run(
                [cls.browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run",
                 "--no-default-browser-check", "--user-data-dir=" + ud, "--virtual-time-budget=4000",
                 "--dump-dom", uri],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        except Exception as e:  # noqa: BLE001
            raise unittest.SkipTest("browser launch failed: %r" % e)
        cls.rc = p.returncode
        cls.dom = p.stdout or ""
        cls.stderr = p.stderr or ""

    def test_rendered_dom(self):
        self.assertEqual(self.rc, 0, self.stderr[-800:])
        dom = self.dom
        self.assertIn("YueJian Studio", dom)
        # the page's own JS must have run: KPI cards rendered (renderOverview -> innerHTML)
        self.assertGreaterEqual(len(re.findall(r'<div class="kpi">', dom)), 3, "KPIs not rendered")
        # sample cards rendered into #cards (renderSamples -> <details>)
        self.assertGreaterEqual(dom.count("<details"), 10, "sample cards not rendered")
        # offline / self-contained
        for bad in ("http://", "https://", "<script src", "<iframe"):
            self.assertNotIn(bad, dom, "page must be offline: %r" % bad)
        # the sanitized export report is generated on load (#report.textContent = buildReport())
        m = re.search(r'<pre id="report"[^>]*>(.*?)</pre>', dom, re.S)
        self.assertTrue(m and len(m.group(1)) > 100, "sanitized report not populated")
        rep = json.loads(m.group(1))
        self.assertEqual(rep.get("schema"), "yuejian-eval/sanitized-report/1")
        for k in ("relation_metrics", "span_metrics", "stress_metrics", "samples", "span_rows"):
            self.assertIn(k, rep)
        # sanitized: no raw answer/evidence verbatim in the report (demo fixtures use these markers)
        self.assertNotIn("SECRET", m.group(1))


if __name__ == "__main__":
    unittest.main()
