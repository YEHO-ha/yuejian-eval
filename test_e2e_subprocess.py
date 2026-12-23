"""Process-level end-to-end tests: the real CLI and demo run as *subprocesses* on
external-style files, producing a self-contained offline HTML + JSON.

Why this exists: every other test calls `main()` in-process. That does not prove the
shipped entry points work from a real command line, that files are actually written to
disk, or that the produced HTML is self-contained (no external refs / no scripts). These
are the "can I actually install and run it on my own data" guarantees. Here we copy the
bundled fixtures into a fresh temp dir (simulating a user's own files) and drive the real
program with subprocess.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
ENTRY = os.path.join(HERE, "yuejian_eval.py")
DEMO = os.path.join(HERE, "tools", "demo.py")


def _env():
    e = dict(os.environ)
    e["PYTHONIOENCODING"] = "utf-8"
    return e


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _assert_self_contained(testcase, html):
    # Offline/self-contained: no network references and no external sub-resources.
    # Inline <style>/<script> are allowed (the Studio is deliberately one file); external
    # script/link/iframe targets are not.
    low = html.lower()
    for bad in ("http://", "https://", "<iframe", "<script src", "src=\"http", "href=\"http"):
        testcase.assertNotIn(bad, low, "HTML must be offline/self-contained: found %r" % bad)
    testcase.assertIn("charset", low)


class E2ESubprocessTest(unittest.TestCase):
    def test_external_files_cli_subprocess(self):
        """Copy fixtures into a temp 'external' dir and run the real CLI end-to-end."""
        ext = tempfile.mkdtemp()
        for name in ("examples.jsonl", "demo-a.jsonl", "demo-b.jsonl"):
            shutil.copy(os.path.join(DATA, name), os.path.join(ext, name))
        out_html = os.path.join(ext, "review.html")
        out_json = os.path.join(ext, "review.json")
        proc = subprocess.run(
            [sys.executable, ENTRY,
             os.path.join(ext, "examples.jsonl"),
             "--predictions", os.path.join(ext, "demo-a.jsonl"),
             "--baseline", os.path.join(ext, "demo-b.jsonl"),
             "--html", out_html, "--report", out_json,
             "--report-format", "json", "--demo"],
            cwd=HERE, env=_env(), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, "CLI failed: %s\n%s" % (proc.stdout[-500:], proc.stderr[-2000:]))
        self.assertTrue(os.path.exists(out_html), "html not written")
        self.assertTrue(os.path.exists(out_json), "json report not written")
        with open(out_json, encoding="utf-8") as fh:
            rep = json.load(fh)
        self.assertEqual(rep["total"], 36)
        self.assertIn("completed", rep["status"])
        self.assertIn("abstained", rep["status"])
        self.assertIn("failed", rep["status"])
        self.assertIn("macro_f1", rep)
        self.assertIn("sha256", rep)
        self.assertIn("regression", rep)
        # the baseline comparison must actually be present, not silently dropped
        self.assertIsNotNone(rep.get("regression"))
        html = _read(out_html)
        # --html produces the single-file Studio report (inline filtering script, offline)
        self.assertIn("YueJian Studio", html)
        self.assertIn("<details", html)
        _assert_self_contained(self, html)

    def test_demo_entrypoint_subprocess(self):
        """`tools/demo.py --out DIR` must run offline as a real process and write a report."""
        out = tempfile.mkdtemp()
        env = _env()
        # from the source tree the package isn't installed; put the repo root on the path
        env["PYTHONPATH"] = HERE + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        proc = subprocess.run(
            [sys.executable, DEMO, "--out", out],
            cwd=HERE, env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, "demo failed: %s\n%s" % (proc.stdout[-500:], proc.stderr[-2000:]))
        found = [f for f in os.listdir(out) if f.endswith(".html")]
        self.assertTrue(found, "demo wrote no html into --out dir: %s" % os.listdir(out))
        html = _read(os.path.join(out, found[0]))
        self.assertIn("YueJian Studio", html)
        _assert_self_contained(self, html)

    def test_cli_bad_input_exit_nonzero(self):
        """A missing samples file must fail loudly (non-zero), not silently claim success."""
        d = tempfile.mkdtemp()
        proc = subprocess.run(
            [sys.executable, ENTRY, os.path.join(d, "does_not_exist.jsonl"),
             "--predictions", os.path.join(DATA, "demo-a.jsonl")],
            cwd=HERE, env=_env(), capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()

