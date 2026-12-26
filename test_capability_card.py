"""Tests for tools/capability_card.py (self-contained capability dashboard + honesty gate)."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "tools"))
import capability_card as C  # noqa: E402


def _manifest(items, **kw):
    m = {"title": "T", "subtitle": "s", "items": items}
    m.update(kw)
    return m


class TestBuildCard(unittest.TestCase):
    def test_basic_ok(self):
        m = _manifest([
            {"name": "A", "task": "relation", "metric": "acc", "value": 0.83,
             "baseline": 0.62, "verified": True, "provenance": "r535 3seed"},
            {"name": "B", "task": "span", "metric": "char_f1", "value": 0.78,
             "baseline": 0.0, "verified": True, "provenance": "r559 rerun"},
        ])
        res = C.build_card(m)
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["n_items"], 2)
        self.assertEqual(res["n_verified"], 2)
        self.assertFalse(res["blocked"])
        cols = [b for b in res["spec"]["blocks"] if b["type"] == "table"][0]["columns"]
        self.assertIn("来源", cols)

    def test_blocked_verified_without_provenance(self):
        m = _manifest([{"name": "C", "metric": "acc", "value": 0.9, "verified": True, "provenance": ""}])
        res = C.build_card(m)
        self.assertTrue(res["blocked"])
        self.assertEqual(res["status"], "blocked")
        self.assertEqual(res["n_missing_provenance"], 1)

    def test_missing_provenance_unverified_not_blocked(self):
        m = _manifest([{"name": "D", "metric": "acc", "value": 0.5, "verified": False, "provenance": ""}])
        res = C.build_card(m)
        self.assertFalse(res["blocked"])
        self.assertEqual(res["n_unverified"], 1)

    def test_allow_unverified_not_blocked(self):
        m = _manifest([{"name": "E", "metric": "acc", "value": 0.9, "verified": True, "provenance": ""}])
        res = C.build_card(m, require_provenance=False)
        self.assertFalse(res["blocked"])
        self.assertGreaterEqual(res["n_missing_provenance"], 1)

    def test_nonbool_verified_coerced(self):
        m = _manifest([{"name": "F", "metric": "acc", "value": 0.7, "verified": "yes", "provenance": "p"}])
        res = C.build_card(m)
        self.assertEqual(res["n_unverified"], 1)  # "yes" -> False
        self.assertTrue(any("verified 非 bool" in w for w in res["warnings"]))

    def test_leakage_flag_counted(self):
        m = _manifest([{"name": "G", "metric": "char_f1", "value": 0.99, "verified": True,
                        "provenance": "in-domain", "leakage": True}])
        res = C.build_card(m)
        self.assertEqual(res["n_leakage"], 1)
        # leakage item excluded from bars
        self.assertFalse(any(b["type"] == "bars" for b in res["spec"]["blocks"]))

    def test_bars_only_when_uniform_metric(self):
        m = _manifest([
            {"name": "A", "metric": "acc", "value": 0.8, "verified": True, "provenance": "p"},
            {"name": "B", "metric": "acc", "value": 0.7, "verified": True, "provenance": "p"},
        ])
        res = C.build_card(m)
        bars = [b for b in res["spec"]["blocks"] if b["type"] == "bars"]
        self.assertEqual(len(bars), 1)
        self.assertEqual(set(bars[0]["data"].keys()), {"A", "B"})

    def test_no_bars_when_mixed_metric(self):
        m = _manifest([
            {"name": "A", "metric": "acc", "value": 0.8, "verified": True, "provenance": "p"},
            {"name": "B", "metric": "char_f1", "value": 0.7, "verified": True, "provenance": "p"},
        ])
        res = C.build_card(m)
        self.assertFalse(any(b["type"] == "bars" for b in res["spec"]["blocks"]))

    def test_empty_items_ok(self):
        res = C.build_card(_manifest([]))
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["n_items"], 0)

    def test_html_self_contained(self):
        m = _manifest([{"name": "A", "metric": "acc", "value": 0.8, "verified": True, "provenance": "p"}])
        res = C.render_card_html(m)
        self.assertIn("<html", res["html"])
        self.assertNotIn("http://", res["html"])
        self.assertNotIn("https://", res["html"])
        self.assertIn("A", res["html"])


class TestCLI(unittest.TestCase):
    def _run(self, manifest_path, out, extra=None):
        argv = ["--manifest", manifest_path, "--out", out] + (extra or [])
        return C.main(argv)

    def test_cli_exit0_ok(self):
        d = tempfile.mkdtemp()
        mp = os.path.join(d, "m.json")
        with open(mp, "w", encoding="utf-8") as f:
            json.dump(_manifest([{"name": "A", "metric": "acc", "value": 0.8,
                                  "verified": True, "provenance": "p"}]), f)
        out = os.path.join(d, "c.html")
        rc = self._run(mp, out)
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(out))

    def test_cli_exit1_blocked(self):
        d = tempfile.mkdtemp()
        mp = os.path.join(d, "m.json")
        with open(mp, "w", encoding="utf-8") as f:
            json.dump(_manifest([{"name": "A", "metric": "acc", "value": 0.8,
                                  "verified": True, "provenance": ""}]), f)
        out = os.path.join(d, "c.html")
        rc = self._run(mp, out)
        self.assertEqual(rc, 1)

    def test_cli_exit2_missing_file(self):
        d = tempfile.mkdtemp()
        rc = self._run(os.path.join(d, "nope.json"), os.path.join(d, "c.html"))
        self.assertEqual(rc, 2)

    def test_cli_allow_unverified_exit0(self):
        d = tempfile.mkdtemp()
        mp = os.path.join(d, "m.json")
        with open(mp, "w", encoding="utf-8") as f:
            json.dump(_manifest([{"name": "A", "metric": "acc", "value": 0.8,
                                  "verified": True, "provenance": ""}]), f)
        out = os.path.join(d, "c.html")
        rc = self._run(mp, out, ["--allow-unverified"])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
