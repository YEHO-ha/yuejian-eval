"""End-to-end character-span (localization) evaluation -> offline reports.

Complements the relation-level eval_report with the *localization* dimension, kept fully separate
(relation / faithfulness / localization are distinct capabilities). Reuses span_backend.char_span_prf
for the metric (character-level micro P/R/F1, fixed denominator, unknown/failed/partial reported,
clean-row false-alarm rate).

Inputs:
  --gold gold.jsonl : rows {id, answer, gold_spans:[[start,end],...] or null, source?}
  --pred pred.jsonl : rows {id, status: completed|partial|failed, spans:[{start,end,text?}...]}
                      (a sample with no span -> status=completed, spans=[] ; missing row -> unknown)

Outputs (any combination; at least one required):
  --out HTML        : self-contained offline HTML report
  --spec-out JSON   : report spec JSON (blocks) for the HTML renderer
  --json-out JSON   : machine-readable metrics JSON {title, metrics}
  --md-out MD       : readable Markdown report

Unicode codepoint coordinates only (never byte / token / UTF-16 offsets). Out-of-range or text-mismatched
gold/pred spans and duplicate/malformed input are rejected up front with a readable error and non-zero exit
(no silent sample dropping, no fabricated success).

Usage:
  python -m yuejian_tools.span_eval --gold spans.jsonl --pred preds.jsonl \
      --out span_report.html --json-out metrics.json --md-out report.md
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
    rows = []
    with open(p, encoding="utf-8-sig") as fh:
        for i, line in enumerate(fh, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError as error:
                    raise ValueError("%s:%d: invalid JSON (%s)" % (os.path.basename(p), i, error))
    return rows


def _err(message):
    print("ERROR: " + message, file=sys.stderr)
    return 2


def _answer_of(row):
    return row.get("answer") or row.get("text") or ""


def _validate_gold(gold):
    if not gold:
        raise ValueError("empty gold file: no rows")
    seen = set()
    for i, row in enumerate(gold, 1):
        rid = row.get("id")
        if not isinstance(rid, str) or not rid.strip():
            raise ValueError("gold row %d: missing/invalid id" % i)
        if rid in seen:
            raise ValueError("gold row %d: duplicate id %r" % (i, rid))
        seen.add(rid)
        ans = _answer_of(row)
        gs = row.get("gold_spans")
        if gs is None:
            continue  # unknown label (relation-only) -> allowed, excluded downstream
        if not isinstance(gs, list):
            raise ValueError("gold %r: gold_spans must be a list or null" % rid)
        for sp in gs:
            if not (isinstance(sp, (list, tuple)) and len(sp) == 2
                    and type(sp[0]) is int and type(sp[1]) is int
                    and 0 <= sp[0] < sp[1] <= len(ans)):
                raise ValueError("gold %r: invalid/out-of-range gold span %r for answer len %d" % (rid, list(sp) if hasattr(sp, "__iter__") else sp, len(ans)))


def _validate_preds(pred_map, answer_by_id):
    for pid, rec in pred_map.items():
        if pid not in answer_by_id:
            continue  # extra prediction rows are ignored by metrics, not an error
        ans = answer_by_id[pid]
        for j, sp in enumerate(rec.get("spans") or []):
            if not isinstance(sp, dict) or not isinstance(sp.get("start"), int) or not isinstance(sp.get("end"), int):
                raise ValueError("pred %r: span %d has non-int bounds" % (pid, j))
            a, b = sp["start"], sp["end"]
            if not (0 <= a < b <= len(ans)):
                raise ValueError("pred %r: span %d out of range [%d,%d) for answer len %d" % (pid, j, a, b, len(ans)))
            if "text" in sp and ans[a:b] != sp["text"]:
                raise ValueError("pred %r: span %d text mismatch: answer[%d:%d]=%r != %r" % (pid, j, a, b, ans[a:b], sp["text"]))


def _metrics_md(m, title):
    lines = ["# %s" % title, "", "| metric | value |", "|---|---|"]
    for k in ("n_rows", "precision", "recall", "f1", "char_tp", "char_fp", "char_fn",
              "gold_unknown", "unknown", "failed", "partial", "clean_rows", "clean_scored",
              "clean_false_alarm_rows", "clean_false_alarm_rate"):
        lines.append("| %s | %s |" % (k, m.get(k)))
    if m.get("per_source"):
        lines += ["", "## per-source", "",
                  "| source | n | precision | recall | f1 | clean_false_alarm_rows |",
                  "|---|---|---|---|---|---|"]
        for src, v in m["per_source"].items():
            lines.append("| %s | %s | %s | %s | %s | %s |" % (
                src, v["n"], v["precision"], v["recall"], v["f1"], v["clean_false_alarm_rows"]))
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Character-span localization evaluation -> offline HTML / JSON / Markdown reports.")
    ap.add_argument("--gold", required=True, help="gold JSONL {id, answer, gold_spans:[[s,e]] or null, source?}")
    ap.add_argument("--pred", required=True, help="pred JSONL {id, status, spans:[{start,end,text?}]}")
    ap.add_argument("--title", default="YUEJIAN Span Eval report")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--out", help="offline HTML report path")
    ap.add_argument("--spec-out", help="report spec JSON path (for the HTML renderer)")
    ap.add_argument("--json-out", help="machine-readable metrics JSON path")
    ap.add_argument("--md-out", help="readable Markdown report path")
    a = ap.parse_args(argv)
    try:
        if not any([a.out, a.spec_out, a.json_out, a.md_out]):
            raise ValueError("provide at least one output: --out / --spec-out / --json-out / --md-out")
        gold = _load(a.gold)
        pred_map = load_preds(a.pred)
        answer_by_id = {r["id"]: _answer_of(r) for r in gold if isinstance(r.get("id"), str)}
        _validate_gold(gold)
        _validate_preds(pred_map, answer_by_id)
        spec, m = build_spec(gold, pred_map, a.title, a.subtitle)
        if a.out:
            write_report(spec, a.out)
        if a.spec_out:
            with open(a.spec_out, "w", encoding="utf-8") as fh:
                json.dump(spec, fh, ensure_ascii=False, indent=2)
        if a.json_out:
            with open(a.json_out, "w", encoding="utf-8") as fh:
                json.dump({"title": a.title, "metrics": m}, fh, ensure_ascii=False, indent=2)
        if a.md_out:
            with open(a.md_out, "w", encoding="utf-8") as fh:
                fh.write(_metrics_md(m, a.title))
        print(json.dumps({"out": str(a.out) if a.out else None, "n_rows": m["n_rows"],
                          "precision": m["precision"], "recall": m["recall"], "f1": m["f1"],
                          "gold_unknown": m.get("gold_unknown", 0), "unknown": m["unknown"],
                          "failed": m["failed"], "partial": m["partial"]},
                         ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as error:
        return _err(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
