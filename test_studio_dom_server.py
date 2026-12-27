"""Node-DOM interaction test for the Studio SPA (no browser binary needed).

Starts the real Studio server, then runs the page's OWN inline JS under a minimal Node DOM shim (native
fetch -> real /api/run), and asserts the rendered DOM: 30 samples -> >30 table rows and >0 span highlights,
metrics f1 == engine 0.8676. Skips when Node is unavailable. This is the interactive counterpart to the
string/HTTP tests: the shipped app script actually fetches, runs, and renders.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import yuejian_eval as yj  # noqa: E402
from tools import studio_server as ss  # noqa: E402

HARNESS = os.path.join(HERE, "studio_dom_harness.js")


class StudioDomServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = shutil.which("node")
        if not cls.node:
            raise unittest.SkipTest("node not found")
        import uuid
        cls.home = os.path.join(os.getcwd(), ".yjdom_" + uuid.uuid4().hex[:8])
        os.environ["YJ_STUDIO_HOME"] = cls.home
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), ss.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:%d" % cls.port

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join(2)
        cls.httpd.server_close()
        os.environ.pop("YJ_STUDIO_HOME", None)
        shutil.rmtree(cls.home, ignore_errors=True)

    def test_dom_interaction(self):
        p = subprocess.run([self.node, HARNESS, self.base], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        out = (p.stdout or "").strip()
        m = re.search(r"SELFTEST (\{.*\})", out)
        self.assertIsNotNone(m, "no SELFTEST from harness; out=%r err=%r" % (out[:200], (p.stderr or "")[:200]))
        d = json.loads(m.group(1))
        self.assertTrue(d["ok"], d)
        self.assertEqual(d["task"], "span")
        self.assertGreater(d["rows"], 30)     # 30 gold + header row
        self.assertGreater(d["hl"], 0)        # span highlights actually rendered
        self.assertGreater(d.get("detail", 0), 0)  # per-sample detail drawer content generated
        self.assertAlmostEqual(d["f1"], 0.8676, places=3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
