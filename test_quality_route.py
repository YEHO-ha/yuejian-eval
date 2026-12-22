import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import quality_route as qr  # noqa: E402


class QualityRouteTest(unittest.TestCase):
    def test_routes_by_length(self):
        lens = {"a": 10, "b": 200}
        short = {"a": "insufficient"}
        long_ = {"b": "supports"}
        routed, missing = qr.route_by_length(lens, short, long_, 100)
        self.assertEqual(routed, {"a": "insufficient", "b": "supports"})
        self.assertEqual(missing, [])

    def test_missing(self):
        lens = {"a": 10, "b": 200}
        routed, missing = qr.route_by_length(lens, {}, {}, 100)
        self.assertEqual(routed, {})
        self.assertEqual(sorted(missing), ["a", "b"])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            s = os.path.join(d, "s.jsonl")
            with open(s, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "a", "evidence": "short", "reference": {"relation": "insufficient"}})+"\n")
                fh.write(json.dumps({"id": "b", "evidence": "x"*200, "reference": {"relation": "supports"}})+"\n")
            sp = os.path.join(d, "short.jsonl"); lp = os.path.join(d, "long.jsonl")
            open(sp, "w", encoding="utf-8").write(json.dumps({"id": "a", "pred": "insufficient"})+"\n")
            open(lp, "w", encoding="utf-8").write(json.dumps({"id": "b", "pred": "supports"})+"\n")
            out = os.path.join(d, "o.jsonl")
            rc = qr.main(["--samples", s, "--pred", "short="+sp, "--pred", "long="+lp, "--threshold", "100", "--out", out])
            self.assertEqual(rc, 0)
            self.assertEqual(open(out, encoding="utf-8").read().count("\n"), 2)


if __name__ == "__main__":
    unittest.main()
