#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""knob_audit — no-harm / capability-retention audit of a post-processing knob.

Applies a calibration knob (press the over-predicted class / guarded boost of an
under-predicted target; see calib_auto) to one or MORE evaluation sets, and reports
per-set, per-class F1 BEFORE vs AFTER, so you can see whether the knob *hurts* any
class ("keeps the original capability") rather than only whether macro goes up.

This is the "原能力保持 / no-harm" gate for the verified robust knob: a knob that
raises macro but silently tanks one class is flagged `harmful`.

Rows: data {id,claim,evidence,gold}; probs {order,probs} aligned by row order.

CLI:
  python -m yuejian_tools.knob_audit \
      --set dev2=examples/data/nat_tristate_dev2.jsonl:examples/data/g25_dev2_probs.jsonl \
      [--set n03=...:...] [--down-insufficient 0.5] [--target supports] [--tol 0.01] \
      [--out audit.json]
Each --set is  name|DATA_PATH|PROBS_PATH  (pipe-separated so Windows drive colons are safe).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import error_attrib as ea  # noqa: E402
import calib_auto as ca  # noqa: E402


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _parse_set(spec):
    parts = spec.split("|")
    if len(parts) != 3:
        raise ValueError("bad --set %r, need name|DATA|PROBS" % spec)
    return {"name": parts[0], "data": parts[1], "probs": parts[2]}


def _pred_conf(order, probs):
    idx = max(range(len(probs)), key=lambda i: probs[i])
    top = probs[idx]
    srt = sorted(probs, reverse=True)
    second = srt[1] if len(srt) > 1 else 0.0
    return order[idx], top, top - second


def _gate(data, probs, conf, margin):
    """Return coverage/accuracy at a confidence+margin gate, plus the sorted conf list."""
    golds = {r.get("id"): r.get("gold") for r in data if r.get("id") is not None}
    covered = 0; correct = 0; scored = []
    for d, p in zip(data, probs):
        lab, c, m = _pred_conf(p["order"], p["probs"])
        g = d.get("gold", golds.get(d.get("id")))
        scored.append((c, lab == g))
        if c >= conf and m >= margin:
            covered += 1
            if lab == g:
                correct += 1
    n = len(data)
    cov = covered / float(n) if n else 0.0
    acc = correct / float(covered) if covered else 0.0
    return cov, acc, covered, scored


def _acc_topk(scored, k):
    top = sorted(scored, key=lambda x: x[0], reverse=True)[:k]
    return sum(1 for _, ok in top if ok) / float(k) if k else 0.0


def audit_one(name, data_path, probs_path, down_insufficient=1.0, target="supports",
              trigger=0.28, weight=2.5, ratio=0.6, tol=0.01, label="supports",
              gate_conf=None, gate_margin=0.0):
    data = _load(data_path)
    probs = _load(probs_path)
    before = ea.diagnose(data, probs, label)
    adj, info = ca.adjust_probs(probs, trigger, weight, ratio, down_insufficient, target)
    after = ea.diagnose(data, adj, label)
    per = {}
    harmful = []
    for c in before["per_class"]:
        fb = before["per_class"][c]["F1"]
        fa = after["per_class"][c]["F1"]
        d = round(fa - fb, 4)
        per[c] = {"F1_before": fb, "F1_after": fa, "delta": d}
        if d < -tol:
            harmful.append(c)
    out = {
        "name": name, "n": len(data),
        "macro_before": before["macro_f1"], "macro_after": after["macro_f1"],
        "macro_delta_pp": round(100.0 * (after["macro_f1"] - before["macro_f1"]), 2),
        "per_class": per,
        "knob_enabled": info["enabled"],
        "harmful_classes": harmful,
        "harmful": bool(harmful),
    }
    if gate_conf is not None:
        cb, ab, kb, _ = _gate(data, probs, gate_conf, gate_margin)
        ca_, aa, ka, scored_a = _gate(data, adj, gate_conf, gate_margin)
        # matched-coverage accuracy: at the SAME covered count as baseline, does the knob help?
        matched = _acc_topk(scored_a, kb)
        out["gate"] = {
            "conf": gate_conf, "margin": gate_margin,
            "coverage_before": round(cb, 4), "coverage_after": round(ca_, 4),
            "acc_before": round(ab, 4), "acc_after": round(aa, 4),
            "covered_before": kb, "covered_after": ka,
            "matched_coverage_acc_after": round(matched, 4),
            "matched_acc_delta": round(matched - ab, 4),
        }
    return out


def audit(sets, down_insufficient=1.0, target="supports", trigger=0.28, weight=2.5,
          ratio=0.6, tol=0.01, label="supports", gate_conf=None, gate_margin=0.0):
    results = [audit_one(s["name"], s["data"], s["probs"], down_insufficient, target,
                         trigger, weight, ratio, tol, label, gate_conf, gate_margin) for s in sets]
    mean_delta = round(sum(r["macro_delta_pp"] for r in results) / len(results), 2) if results else 0.0
    rep = {
        "knob": {"down_insufficient": down_insufficient, "target": target, "trigger": trigger,
                 "weight": weight, "ratio": ratio, "tol": tol},
        "sets": results,
        "summary": {"n_sets": len(results), "mean_macro_delta_pp": mean_delta,
                    "any_harmful": any(r["harmful"] for r in results)},
        "note": "post-processing knob, NOT model capability; checks per-class F1 drop > tol (harm) so a macro gain that tanks a class is flagged; validate per corpus",
    }
    if gate_conf is not None and results and all("gate" in r for r in results):
        rep["summary"]["gate"] = {
            "conf": gate_conf, "margin": gate_margin,
            "mean_matched_acc_delta": round(sum(r["gate"]["matched_acc_delta"] for r in results) / len(results), 4),
            "any_gate_harmful": any(r["gate"]["matched_acc_delta"] < -0.01 for r in results),
            "note": "matched-coverage accuracy delta (knob vs baseline at equal covered count); <-1pp on a set = gate-harmful there",
        }
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(prog="knob_audit", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append", required=True, dest="sets",
                    help="name|DATA|PROBS (repeatable)")
    ap.add_argument("--down-insufficient", type=float, default=1.0)
    ap.add_argument("--target", default="supports")
    ap.add_argument("--trigger", type=float, default=0.28)
    ap.add_argument("--weight", type=float, default=2.5)
    ap.add_argument("--ratio", type=float, default=0.6)
    ap.add_argument("--tol", type=float, default=0.01)
    ap.add_argument("--label", default="supports")
    ap.add_argument("--gate-conf", type=float, default=None,
                    help="optional: also report gate coverage/accuracy before vs after at conf>=this (and matched-coverage accuracy)")
    ap.add_argument("--gate-margin", type=float, default=0.0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    rep = audit([_parse_set(s) for s in a.sets], a.down_insufficient, a.target, a.trigger,
                a.weight, a.ratio, a.tol, a.label, a.gate_conf, a.gate_margin)
    if a.out:
        json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
