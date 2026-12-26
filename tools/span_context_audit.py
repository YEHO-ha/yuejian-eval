#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""span_context_audit — is a span localizer's score CONTEXT-DEPENDENT?

Span/discrepancy localization is often solved by comparing the answer against source
context. If you evaluate such a model with, vs without, the source context and the score
collapses without it, that score is "context load-bearing" and must never be quoted as
plain-input capability. This tool takes per-row gold spans plus the model's predicted
spans under two conditions and reports char-level P/R/F1 for each, the delta, and a verdict.

Row: {"gold": [[s,e],...], "with_context": [[s,e],...], "without_context": [[s,e],...]}
(spans may also be {"start","end"} dicts). Coordinates are char offsets; char-set micro P/R/F1.

Verdict: context_load_bearing (F1_with - F1_without >= 0.20),
         context_hurts (delta <= -0.20), robust (|delta| < 0.05), mixed otherwise.

CLI:
  python -m yuejian_tools.span_context_audit --in rows.jsonl [--load-bearing-gap 0.20] [--out r.json]
Exit 1 if any condition is context_load_bearing (i.e. a quotable score depends on context).
"""
import argparse
import json
import sys


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _chars(spans):
    s = set()
    for sp in spans or []:
        if isinstance(sp, dict):
            a, b = sp.get("start"), sp.get("end")
        elif isinstance(sp, (list, tuple)) and len(sp) >= 2:
            a, b = sp[0], sp[1]
        else:
            continue
        try:
            a, b = int(a), int(b)
        except (TypeError, ValueError):
            continue
        for i in range(max(0, a), max(0, b)):
            s.add(i)
    return s


def _prf(preds, golds):
    tp = sum(len(p & g) for p, g in zip(preds, golds))
    npred = sum(len(p) for p in preds)
    ngold = sum(len(g) for g in golds)
    P = tp / npred if npred else 0.0
    R = tp / ngold if ngold else 0.0
    F = 2 * P * R / (P + R) if (P + R) else 0.0
    return {"P": round(P, 4), "R": round(R, 4), "F1": round(F, 4),
            "pred_chars": npred, "gold_chars": ngold}


def audit(rows, load_bearing_gap=0.20):
    gold = [_chars(r.get("gold") or r.get("gold_spans")) for r in rows]
    withc = [_chars(r.get("with_context")) for r in rows]
    noc = [_chars(r.get("without_context")) for r in rows]
    fw = _prf(withc, gold)
    fn = _prf(noc, gold)
    delta = round(fw["F1"] - fn["F1"], 4)
    if delta >= load_bearing_gap:
        verdict = "context_load_bearing"
    elif delta <= -load_bearing_gap:
        verdict = "context_hurts"
    elif abs(delta) < 0.05:
        verdict = "robust"
    else:
        verdict = "mixed"
    return {
        "n_rows": len(rows),
        "with_context": fw,
        "without_context": fn,
        "delta_F1": delta,
        "precision_gap": round(fw["P"] - fn["P"], 4),
        "load_bearing_gap": load_bearing_gap,
        "verdict": verdict,
        "context_load_bearing": verdict == "context_load_bearing",
        "note": "if delta_F1 >= load_bearing_gap the score depends on source context and must not be quoted as plain-input capability",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="span_context_audit", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", required=True, dest="inp")
    ap.add_argument("--load-bearing-gap", type=float, default=0.20)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    rep = audit(_load(a.inp), a.load_bearing_gap)
    text = json.dumps(rep, ensure_ascii=False, indent=2)
    if a.out:
        open(a.out, "w", encoding="utf-8", newline="\n").write(text + "\n")
    print(text)
    return 1 if rep["context_load_bearing"] else 0


if __name__ == "__main__":
    sys.exit(main())
