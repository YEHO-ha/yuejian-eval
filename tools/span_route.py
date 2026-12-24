"""Route a span prediction between a deterministic rule and a model: rule-primary, model only when it is confident.

Why this file exists (measured, 2026-12-24, Cantonese numeric-misattribution 870 rows):
    model alone @thr .5 : char F1 .7091  BUT row-level false alarms on clean rows **61.8%**
    numeric-slot rule   : char F1 .9952  row-level false alarms **0.0%**
    naive fallback      : F1 .7574 with the same 61.8% false alarms  <-- falling back to the model is WORSE than abstaining
    gated fallback .90  : F1 .9938, false alarms 0.2%
    gated fallback .95  : F1 .9952, false alarms 0.0%  (i.e. the model stops contributing, which is the honest answer)

So the recipe is: ask the rule first; only consult the model when the rule is silent AND the model's own row confidence
clears a high gate. A silent rule means "no numeric inconsistency", which is not the same as "no hallucination", so the
route records the source per row and the caller decides whether an abstention needs a human.

Input rows: {"id", "answer", "evidence", "scores" (optional, per-character model probability), "spans"/"gold_spans"}.

Usage:
  python -m yuejian_tools.span_route --data examples/num_slot/chars_yue_mis_870.jsonl [--gate .95] [--thr .5] [--out r.html]
"""
import argparse
import json

try:
    from .slot_num import mismatch_spans
except ImportError:  # source checkout
    try:
        from tools.slot_num import mismatch_spans
    except ImportError:
        from slot_num import mismatch_spans

__version__ = "0.5.19"

SOURCES = ("rule", "model", "none")


def spans_from_char_scores(scores, thr=0.5):
    """Threshold a per-character probability list into [(start, end)] runs."""
    out, start = [], None
    for i, p in enumerate(scores or []):
        if p >= thr and start is None:
            start = i
        elif p < thr and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(scores)))
    return out


def route_row(row, gate=0.95, thr=0.5):
    """Return (spans, source). Rule first; the model only when the rule is silent and its row confidence >= gate."""
    rule = mismatch_spans(row.get("answer") or "", row.get("evidence") or "", "surface")
    if rule:
        return rule, "rule"
    scores = row.get("scores") or []
    if scores and max(scores) >= gate:
        model = spans_from_char_scores(scores, thr)
        if model:
            return model, "model"
    return [], "none"


def route(rows, gate=0.95, thr=0.5):
    out = []
    for r in rows:
        spans, src = route_row(r, gate, thr)
        out.append({"id": r.get("id"), "spans": spans, "source": src})
    return out


def _gold_chars(row):
    gold = set()
    for sp in (row.get("gold_spans") or row.get("spans") or []):
        if isinstance(sp, dict):
            gold.update(range(int(sp["start"]), int(sp["end"])))
        else:
            gold.update(range(int(sp[0]), int(sp[1])))
    return gold


def audit(rows, gate=0.95, thr=0.5):
    """Score the route against gold; also report how many rows each source produced, and the model's own FA when used
    WITHOUT the rule, so the comparison stays visible."""
    tp = fp = fn = 0
    n_pos = n_neg = det = fa = 0
    counts = {s: 0 for s in SOURCES}
    model_tp = model_fp = model_fn = 0
    for r in rows:
        gold = _gold_chars(r)
        spans, src = route_row(r, gate, thr)
        pred = {i for a, b in spans for i in range(a, b)}
        counts[src] += 1
        tp += len(gold & pred); fp += len(pred - gold); fn += len(gold - pred)
        if gold:
            n_pos += 1; det += 1 if pred else 0
        else:
            n_neg += 1; fa += 1 if pred else 0
        m = {i for a, b in spans_from_char_scores(r.get("scores") or [], thr) for i in range(a, b)}
        model_tp += len(gold & m); model_fp += len(m - gold); model_fn += len(gold - m)

    def prf(t, p_, f_):
        pr = t / max(t + p_, 1); rc = t / max(t + f_, 1)
        return {"precision": round(pr, 4), "recall": round(rc, 4),
                "f1": round(2 * pr * rc / max(pr + rc, 1e-9), 4)}
    return {"n": len(rows), "gate": gate, "thr": thr, "sources": counts,
            "char": dict(prf(tp, fp, fn), char_tp=tp, char_fp=fp, char_fn=fn),
            "row_detect_pos": round(det / max(n_pos, 1), 4),
            "row_false_alarm_neg": round(fa / max(n_neg, 1), 4),
            "model_only_char": dict(prf(model_tp, model_fp, model_fn),
                                    char_tp=model_tp, char_fp=model_fp, char_fn=model_fn)}


def load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Rule-primary / model-gated span router + audit.")
    ap.add_argument("--data", required=True)
    ap.add_argument("--gate", type=float, default=0.95)
    ap.add_argument("--thr", type=float, default=0.5)
    ap.add_argument("--json-out")
    ap.add_argument("--pred-out", help="write routed spans as pred jsonl for tools/span_eval.py")
    ap.add_argument("--out", help="optional offline HTML")
    a = ap.parse_args(argv)
    rows = load(a.data)
    rep = audit(rows, a.gate, a.thr)
    if a.pred_out:
        with open(a.pred_out, "w", encoding="utf-8", newline="\n") as fh:
            for r, routed in zip(rows, route(rows, a.gate, a.thr)):
                ans = r.get("answer") or ""
                fh.write(json.dumps({"id": routed["id"], "status": "completed" if routed["spans"] else "clean",
                                     "source": routed["source"],
                                     "spans": [{"start": s, "end": e, "text": ans[s:e]} for s, e in routed["spans"]]},
                                    ensure_ascii=False) + "\n")
        rep["pred_out"] = a.pred_out
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if a.out:
        try:
            from .report_html import write_report
        except ImportError:
            try:
                from tools.report_html import write_report
            except ImportError:
                from report_html import write_report
        c = rep["char"]
        blocks = [{"type": "text", "title": "Span route (rule-primary, model gated at %.2f)" % a.gate,
                   "text": ("sources %s | char P=%.4f R=%.4f F1=%.4f | row detection %.4f | false alarm on clean rows "
                            "%.4f | model-only F1 %.4f" % (rep["sources"], c["precision"], c["recall"], c["f1"],
                                                           rep["row_detect_pos"], rep["row_false_alarm_neg"],
                                                           rep["model_only_char"]["f1"]))},
                  {"type": "bars", "title": "routed vs model-only F1",
                   "data": {"routed": c["f1"], "model only": rep["model_only_char"]["f1"]}, "max": 1.0}]
        write_report({"title": "YUEJIAN span route audit", "blocks": blocks}, a.out)
        rep["out"] = a.out
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
