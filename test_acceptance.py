import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import acceptance as ac  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def dump(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def row(i, probs, gold):
    return {"id": i, "order": ORDER, "probs": probs, "gold": gold}


class AcceptanceTest(unittest.TestCase):
    def test_metrics_coverage_and_autoacc(self):
        rows = [row("a", [0.95, 0.03, 0.02], "supports"),
                row("b", [0.5, 0.3, 0.2], "refutes")]
        m = ac.metrics(rows, conf=0.9, margin=0.5)
        self.assertEqual(m["n"], 2)
        self.assertEqual(m["accuracy"], 0.5)
        self.assertEqual(m["auto_n"], 1)
        self.assertEqual(m["coverage"], 0.5)
        self.assertEqual(m["auto_accuracy"], 1.0)

    def test_binary_mode_and_margin(self):
        rows = [row("a", [0.4, 0.35, 0.25], "supports")]
        m = ac.metrics(rows, conf=0.5, margin=0.0, mode="binary")
        self.assertEqual(m["accuracy"], 1.0)

    def test_temperature_sharpens(self):
        rows = [row("a", [0.45, 0.3, 0.25], "supports")]
        cold = ac.metrics(rows, conf=0.5, margin=0.0, temp=0.5)
        warm = ac.metrics(rows, conf=0.5, margin=0.0, temp=2.0)
        self.assertEqual(cold["coverage"], 1.0)
        self.assertEqual(warm["coverage"], 0.0)

    def test_multiseed_mean_std_and_md(self):
        d = tempfile.mkdtemp()
        p1, p2 = os.path.join(d, "s1.jsonl"), os.path.join(d, "s2.jsonl")
        dump(p1, [row("a", [0.95, 0.03, 0.02], "supports")])
        dump(p2, [row("a", [0.2, 0.7, 0.1], "supports")])
        rep = ac.acceptance({"A": [p1, p2]}, conf=0.9, margin=0.5)
        s = rep["scenarios"]["A"]
        self.assertEqual(s["n_seeds"], 2)
        self.assertEqual(s["mean"]["accuracy"], 0.5)
        self.assertEqual(s["std"]["accuracy"], 0.5)
        md = ac.render_md(rep)
        self.assertIn("| A | 2 |", md)


    def test_html_render_offline(self):
        d = tempfile.mkdtemp()
        p1 = os.path.join(d, "s1.jsonl")
        dump(p1, [row("a", [0.95, 0.03, 0.02], "supports")])
        rep = ac.acceptance({"A": [p1]}, conf=0.9, margin=0.5)
        spec = ac.render_spec(rep, "acc", notes="gold caveat")
        self.assertEqual(spec["title"], "acc")
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
        from report_html import render_report
        html_text = render_report(spec)
        self.assertIn("<svg", html_text)
        for bad in ("http://", "https://", "<script"):
            self.assertNotIn(bad, html_text.lower())

    def test_mixed_gates_per_scenario(self):
        d = tempfile.mkdtemp()
        p1, p2 = os.path.join(d, "s1.jsonl"), os.path.join(d, "s2.jsonl")
        dump(p1, [row("a", [0.95, 0.03, 0.02], "supports")])
        dump(p2, [row("a", [0.6, 0.35, 0.05], "supports")])
        rep = ac.acceptance_mixed(["A= " + p1 if False else "A|%s|0.9|0.5|argmax|1.0" % p1,
                                   "B|%s|0.9|0.0|binary|0.7" % p2])
        a, b = rep["scenarios"]["A"], rep["scenarios"]["B"]
        self.assertEqual(a["gate"]["conf"], 0.9)
        self.assertEqual(b["gate"]["temp"], 0.7)
        self.assertEqual(b["gate"]["mode"], "binary")
        md = ac.render_md_mixed(rep)
        self.assertIn("## B", md)

    def test_cli_writes_html(self):
        import contextlib, io
        d = tempfile.mkdtemp()
        p1 = os.path.join(d, "s1.jsonl")
        dump(p1, [row("a", [0.95, 0.03, 0.02], "supports")])
        out_html = os.path.join(d, "acc.html")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = ac.main(["--scenario", "A=%s" % p1, "--conf", "0.9", "--margin", "0.5", "--html", out_html])
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(out_html))
        self.assertIn("<svg", open(out_html, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
