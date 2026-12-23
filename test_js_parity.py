"""Real JS<->Python parity tests: extract the embedded metric functions from the generated
studio.html, execute them with Node (if available), and compare field-for-field against the
authoritative Python implementations. This guards `relMetrics`/`spanMetrics` so the browser's
in-page recompute cannot silently disagree with Python (incl. Unicode code-point handling)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
from span_backend import char_span_prf  # noqa: E402
import studio_workbench as sw  # noqa: E402

NODE = shutil.which("node")


def _extract_fn(html, name):
    sig = "function %s(" % name
    i = html.index(sig)
    j = html.index("{", i)
    depth = 0
    for k in range(j, len(html)):
        c = html[k]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return html[i:k + 1]
    raise ValueError("unbalanced function %s" % name)


def _run_node(cases):
    os.environ.setdefault("YUEJIAN_EXAMPLES", os.path.join(HERE, "examples"))
    td = tempfile.mkdtemp(prefix="jsparity_")
    html_path = os.path.join(td, "studio.html")
    sw.build_html(sw.build_payload(), html_path)
    with open(html_path, encoding="utf-8") as fh:
        html = fh.read()
    js = ("const fs=require('fs');\n"
          "const LABELS=%s;\n" % json.dumps(list(sw.LABELS)) +
          _extract_fn(html, "relMetrics") + "\n" + _extract_fn(html, "spanMetrics") + "\n"
          "const data=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));\n"
          "const out={};for(const k in data){const d=data[k];"
          "out[k]=(d.fn==='relMetrics'?relMetrics:spanMetrics)(d.samples||d.rows,d.preds);}\n"
          "fs.writeFileSync(process.argv[3], JSON.stringify(out), 'utf8');\n")
    js_path = os.path.join(td, "h.js")
    with open(js_path, "w", encoding="utf-8") as fh:
        fh.write(js)
    data_path = os.path.join(td, "d.json")
    out_path = os.path.join(td, "o.json")
    with open(data_path, "w", encoding="utf-8") as fh:
        json.dump(cases, fh, ensure_ascii=False)
    r = subprocess.run([NODE, js_path, data_path, out_path], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError("node failed: %s %s" % (r.stdout, r.stderr))
    with open(out_path, encoding="utf-8") as fh:
        return json.load(fh)


def _close(a, b, tol=1e-4):
    if a is None or b is None:
        return a == b
    return abs(round(float(a), 4) - round(float(b), 4)) <= tol


REL_CASES = {
    "rel_core": {
        "fn": "relMetrics",
        "samples": {
            "a": {"reference": {"relation": "supports"}},
            "b": {"reference": {"relation": "refutes"}},
            "c": {"reference": {"relation": "insufficient"}},
            "d": {"reference": {"relation": "supports"}},
            "e": {"reference": {"relation": "refutes"}},
            "f": {"reference": {}},                       # gold missing -> "missing"
            "g": {"reference": {"relation": None}},       # gold null
            "h": {"reference": {}},                       # gold missing + NO pred -> unknown gold, EXCLUDED (known-only)
            "i": {"reference": {}},                       # gold missing + failed pred -> unknown gold, EXCLUDED (known-only)
        },
        "preds": {
            "a": {"status": "completed", "relation": "supports"},
            "b": {"status": "completed", "relation": "supports"},
            "c": {"status": "completed", "relation": "insufficient"},
            "d": {"status": "failed", "relation": "supports"},
            # e missing (unknown)
            "f": {"status": "completed", "relation": "supports"},
            "g": {"status": "completed", "relation": "refutes"},
            # h missing (unknown) -> pred "missing"
            "i": {"status": "failed", "relation": "supports"},
        },
    }
}

SPAN_CASES = {
    "span_synth": {
        "fn": "spanMetrics",
        "rows": [
            {"id": "a", "answer": "abcdef", "gold_spans": None, "source": "x"},
            {"id": "b", "answer": "abcdef", "gold_spans": [], "source": "x"},
            {"id": "c", "answer": "abcdef", "gold_spans": [], "source": "x"},
            {"id": "d", "answer": "abcdef"},
        ],
        "preds": {"a": {"status": "completed", "spans": [{"start": 0, "end": 2}]},
                  "b": {"status": "completed", "spans": [{"start": 0, "end": 1}]},
                  "c": {"status": "failed", "spans": []}},
    },
    "span_emoji": {
        "fn": "spanMetrics",
        "rows": [
            {"id": "e1", "answer": "  你好😀世界", "gold_spans": [[2, 5]], "source": "emoji"},
            {"id": "e2", "answer": "x😀y", "gold_spans": [[1, 2]], "source": "emoji"},
            {"id": "e3", "answer": "  abc", "gold_spans": [[2, 4]], "source": "ws"},
        ],
        "preds": {"e1": {"status": "completed", "spans": [{"start": 2, "end": 5, "text": "你好😀"}]},
                  "e2": {"status": "completed", "spans": [{"start": 1, "end": 2, "text": "😀"}]},
                  "e3": {"status": "partial", "spans": [{"start": 2, "end": 4, "text": "bc"}]}},
    },
}


@unittest.skipUnless(NODE, "node not available; skipping real JS<->Python parity")
class JSParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = _run_node({**REL_CASES, **SPAN_CASES})

    def test_relation_metrics_parity(self):
        c = REL_CASES["rel_core"]
        py = sw.relation_metrics(c["samples"], c["preds"])
        js = self.out["rel_core"]
        for k in ("n", "completed", "unknown", "failed"):
            self.assertEqual(js[k], py[k], k)
        for k in ("accuracy", "macro_f1"):
            self.assertTrue(_close(js[k], py[k]), "%s js=%r py=%r" % (k, js[k], py[k]))
        for lab in sw.LABELS:
            for f in ("tp", "fp", "fn"):
                self.assertEqual(js["per_class"][lab][f], py["per_class"][lab][f], "%s.%s" % (lab, f))
            for f in ("precision", "recall", "f1"):
                self.assertTrue(_close(js["per_class"][lab][f], py["per_class"][lab][f]),
                                "%s.%s js=%r py=%r" % (lab, f, js["per_class"][lab][f], py["per_class"][lab][f]))
        # dense confusion equal (LABELS+missing x LABELS+missing, integer counts)
        self.assertEqual(js["confusion"], py["confusion"])

    def test_span_metrics_parity(self):
        for name in ("span_synth", "span_emoji"):
            c = SPAN_CASES[name]
            py = char_span_prf(c["rows"], c["preds"])
            js = self.out[name]
            for k in ("char_tp", "char_fp", "char_fn", "unknown", "failed", "partial",
                      "gold_unknown", "clean_rows", "clean_scored", "clean_false_alarm_rows"):
                self.assertEqual(js[k], py[k], "%s.%s js=%r py=%r" % (name, k, js[k], py[k]))
            for k in ("precision", "recall", "f1", "clean_false_alarm_rate"):
                self.assertTrue(_close(js[k], py[k]), "%s.%s js=%r py=%r" % (name, k, js[k], py[k]))


    def test_relation_known_only_denominator(self):
        # P0: unknown gold (reference.relation missing/null) must NOT be counted as a correct
        # "missing==missing". rel_core has 4 unknown + 5 known + 2 correct -> known accuracy 2/5
        # = .4 and macro-F1 = .5 (NOT 4/9 = .4444 / .4667). Locked in both Python and JS.
        c = REL_CASES["rel_core"]
        py = sw.relation_metrics(c["samples"], c["preds"])
        js = self.out["rel_core"]
        self.assertEqual(py["known"], 5)
        self.assertAlmostEqual(py["accuracy"], 0.4, places=4)
        self.assertAlmostEqual(py["macro_f1"], 0.5, places=4)
        self.assertEqual(js["known"], 5)
        self.assertAlmostEqual(js["accuracy"], 0.4, places=4)
        self.assertAlmostEqual(js["macro_f1"], 0.5, places=4)


if __name__ == "__main__":
    unittest.main()
