"""End-to-end character-span (localization) evaluation -> one self-contained offline HTML file.

Complements the relation-level eval_report with the *localization* dimension, kept fully separate
(relation / faithfulness / localization are distinct capabilities). Reuses span_backend.char_span_prf
for the metric (character-level micro P/R/F1, fixed denominator, unknown/failed/partial reported,
clean-row false-alarm rate) and report_html.render_report for the offline HTML (inline SVG, no network).

Inputs:
  --gold gold.jsonl : rows {id, answer, gold_spans:[[start,end],...], source?}
  --pred pred.jsonl : rows {id, status: completed|partial|failed, spans:[{start,end,text?}...]}
                      (a sample with no span -> status=completed, spans=[] ; missing row -> unknown)

Usage:
  python -m yuejian_tools.span_eval --gold spans.jsonl --pred preds.jsonl --out span_report.html
"""
import argparse
import json
import os
import sys

try:  # installed package
    from .span_backend import char_span_prf, load_preds
    from .report_html import write_report
except ImportError:  # source checkout / unittest
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # repo root (span_backend lives there)
    try:
        from tools.span_backend import char_span_prf, load_preds
        from tools.report_html import write_report
    except ImportError:  # direct script with the repo root already importable
        from span_backend import char_span_prf, load_preds
        from report_html import write_report


def build_spec(gold_rows, pred_map, title="YUEJIAN Span Eval report", subtitle=""):
    m = char_span_prf(gold_rows, pred_map)
    desc = ("n_rows=%d; micro P=%.4f R=%.4f F1=%.4f; gold_unknown=%d unknown=%d failed=%d partial=%d; "
            "clean rows=%d (scored=%d), clean false-alarm rate=%s" % (
                m["n_rows"], m["precision"], m["recall"], m["f1"], m.get("gold_unknown", 0),
                m["unknown"], m["failed"], m["partial"], m["clean_rows"],
                m.get("clean_scored", m["clean_rows"]), m["clean_false_alarm_rate"]))
    blocks = [{"type": "text", "title": "Summary", "text": desc},
              {"type": "table", "title": "Character-span metrics",
               "columns": ["metric", "value"],
               "rows": [["precision", m["precision"]], ["recall", m["recall"]], ["f1", m["f1"]],
                        ["char_tp", m["char_tp"]], ["char_fp", m["char_fp"]], ["char_fn", m["char_fn"]],
                        ["gold_unknown", m.get("gold_unknown", 0)],
                        ["unknown", m["unknown"]], ["failed", m["failed"]], ["partial", m["partial"]],
                        ["clean_rows", m["clean_rows"]], ["clean_scored", m.get("clean_scored", m["clean_rows"])],
                        ["clean_false_alarm_rate", m["clean_false_alarm_rate"]]]},
              {"type": "bars", "title": "Precision / Recall / F1",
               "data": {"precision": m["precision"], "recall": m["recall"], "f1": m["f1"]}, "max": 1.0}]
    if m.get("per_source"):
        rows = [[src, v["n"], v["precision"], v["recall"], v["f1"], v["clean_false_alarm_rows"]]
                for src, v in m["per_source"].items()]
        blocks.append({"type": "table", "title": "Per-source",
                       "columns": ["source", "n", "precision", "recall", "f1", "clean_false_alarm_rows"],
                       "rows": rows})
        blocks.append({"type": "bars", "title": "F1 by source",
                       "data": {src: v["f1"] for src, v in m["per_source"].items()}, "max": 1.0})
    spec = {"title": title or "YUEJIAN Span Eval report", "subtitle": subtitle, "blocks": blocks}
    return spec, m


def _load(p):
    with open(p, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Character-span localization evaluation -> offline HTML.")
    ap.add_argument("--gold", required=True, help="gold JSONL {id, answer, gold_spans:[[s,e]], source?}")
    ap.add_argument("--pred", required=True, help="pred JSONL {id, status, spans:[{start,end,text?}]}")
    ap.add_argument("--title", default="YUEJIAN Span Eval report")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--spec-out")
    a = ap.parse_args(argv)
    gold = _load(a.gold)
    pred_map = load_preds(a.pred)
    spec, m = build_spec(gold, pred_map, a.title, a.subtitle)
    write_report(spec, a.out)
    if a.spec_out:
        with open(a.spec_out, "w", encoding="utf-8") as fh:
            json.dump(spec, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"out": str(a.out), "n_rows": m["n_rows"], "precision": m["precision"],
                      "recall": m["recall"], "f1": m["f1"], "gold_unknown": m.get("gold_unknown", 0),
                      "unknown": m["unknown"], "failed": m["failed"], "partial": m["partial"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
