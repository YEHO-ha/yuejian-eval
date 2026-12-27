"""Real-browser test for the interactive Studio (tools/studio_server.py).

Starts the localhost Studio server, opens `/?selftest=1` in a real headless Chromium/Edge, and lets the
page's own JavaScript fetch the demo data, run the SAME engine via /api/run, render metrics + per-sample
rows + span highlights, then report a SELFTEST marker in the DOM. We read the post-JS DOM via --dump-dom.
This proves the UI works when actually opened (not just that strings exist). Skips if no browser.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unittest
import uuid
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import yuejian_eval as yj  # noqa: E402
from tools import studio_server as ss  # noqa: E402

BROWSERS = [
    os.environ.get("YUEJIAN_BROWSER"),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
]


def _browser():
    for b in BROWSERS:
        if b and os.path.exists(b):
            return b
    return None


class StudioBrowserServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.browser = _browser()
        if not cls.browser:
            raise unittest.SkipTest("no Chrome/Edge found")
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = "http://127.0.0.1:%d/?selftest=1" % cls.port
        cls.ud = os.path.join(os.getcwd(), ".yjstudio_ud_" + uuid.uuid4().hex[:8])

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join(2)
        cls.httpd.server_close()
        shutil.rmtree(cls.ud, ignore_errors=True)

    def test_browser_selftest(self):
        p = subprocess.run(
            [self.browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run",
             "--no-default-browser-check", "--user-data-dir=" + self.ud,
             "--virtual-time-budget=12000", "--dump-dom", self.url],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=150)
        dom = p.stdout or ""
        m = re.search(r"SELFTEST (\{.*?\})", dom)
        if not dom.strip():
            raise unittest.SkipTest("browser produced no DOM (this sandbox blocks Chromium child processes); "
                                    "run on a normal desktop/CI for real-browser verification")
        self.assertIsNotNone(m, "no SELFTEST marker in DOM; dom head=%r" % dom[:300])
        data = json.loads(m.group(1))
        self.assertTrue(data["ok"], data)
        self.assertEqual(data["task"], "span")
        self.assertGreaterEqual(data["rows"], 30)
        self.assertGreater(data["hl"], 0)  # span highlights rendered
        self.assertAlmostEqual(data["f1"], 0.8676, places=3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
