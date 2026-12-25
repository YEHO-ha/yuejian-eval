#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""calib_auto.py — label-free auto supports-recall calibration (scenario switch).

A tristate model can be systematically *over-conservative about `supports`* on some
corpora (evidence is sparse / infobox-like -> it abstains to insufficient or over-refutes),
while on other corpora it is already balanced and a supports-prior boost HURTS. This tool
decides, WITHOUT labels, whether to apply a guarded supports boost, using only model output:

  proxy  = mean p(supports) over the batch  (also reports pred-supports% / pred-insuff%)
  enable = proxy < --trigger        (default 0.28; low proxy => model under-credits support)

When enabled, it applies a *guarded* boost to rows where supports is a close runner-up
(argmax != supports and p_supports >= --ratio * p_top): p_supports *= --weight.

Optionally `--down-insufficient <w<1>` first suppresses the (often over-predicted)
insufficient class before argmax -- the prior_adjust-style operation that research r472 shows
is the most robust single knob. The two combine (suppress insufficient + gated supports boost),
which helped the most on some corpora.
Rows where supports already wins, or where it is far behind, are left alone.

If `gold` is present in the rows, it reports macro-F1 per-class before/after; otherwise it
only emits predictions + the decision. Grounded in research r468-r470 (see
docs/CASE_STUDIES.md); the trigger threshold was fit on 5 same-domain subsets and is a
heuristic, not a guarantee -- validate on your corpus.

CLI:
  python -m yuejian_tools.calib_auto --probs p.jsonl [--trigger 0.28] [--weight 2.5]
      [--ratio 0.6] [--down-insufficient 1.0] [--out-preds preds.jsonl] [--out report.json]
"""
import argparse
import json
import sys

LABELS_FALLBACK = ["supports", "refutes", "insufficient"]


def _load(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _argmax(order, probs):
    return order[max(range(len(probs)), key=lambda i: probs[i])]


def _proxies(rows, target="supports"):
    n = len(rows)
    ps = pi = 0
    sp = 0.0
    pt = 0.0
    mx = 0.0
    for r in rows:
        o = r["order"]
        lab = _argmax(o, r["probs"])
        if lab == "supports":
            ps += 1
        elif lab == "insufficient":
            pi += 1
        sp += r["probs"][o.index("supports")]
        if target in o:
            pt += r["probs"][o.index(target)]
        mx += max(r["probs"])
    return {
        "n": n,
        "target": target,
        "pred_supports_pct": round(100.0 * ps / n, 1),
        "pred_insufficient_pct": round(100.0 * pi / n, 1),
        "mean_p_supports": round(sp / n, 4),
        "mean_p_target": round(pt / n, 4),
        "mean_max_prob": round(mx / n, 4),
    }


def _macro_and_per_class(rows, preds, labels):
    conf = {g: {p: 0 for p in labels} for g in labels}
    for r, pr in zip(rows, preds):
        g = r.get("gold")
        if g in conf and pr in conf[g]:
            conf[g][pr] += 1
    per = {}
    for c in labels:
        tp = conf[c][c]
        fn = sum(conf[c].values()) - tp
        fp = sum(conf[g][c] for g in labels) - tp
        P = tp / (tp + fp) if tp + fp else 0.0
        R = tp / (tp + fn) if tp + fn else 0.0
        F = 2 * P * R / (P + R) if P + R else 0.0
        per[c] = {"P": round(P, 4), "R": round(R, 4), "F1": round(F, 4)}
    macro = sum(per[c]["F1"] for c in labels) / len(labels)
    return round(macro, 4), per


def calibrate(rows, trigger=0.28, weight=2.5, ratio=0.6, down_insufficient=1.0,
              target_class="supports"):
    if not rows:
        raise ValueError("no rows")
    labels = rows[0].get("order") or LABELS_FALLBACK
    target = target_class
    # proxies / enable decision use ORIGINAL p(target) (unaffected by insufficient scaling)
    proxies = _proxies(rows, target)
    enabled = proxies["mean_p_target"] < trigger
    preds = []
    out_rows = []
    boosted = 0
    deinsuff = 0
    for r in rows:
        o = r["order"]
        p = r["probs"]
        orig_pred = _argmax(o, p)
        # step 1: optional suppress over-predicted insufficient (prior_adjust-style)
        adj = list(p)
        if down_insufficient != 1.0 and "insufficient" in o:
            adj[o.index("insufficient")] = adj[o.index("insufficient")] * down_insufficient
        si = o.index(target)
        top = max(adj)
        pred = _argmax(o, adj)
        b = False
        # step 2: guarded target boost only if enabled and target is a close runner-up
        if enabled and pred != target and adj[si] >= ratio * top:
            adj[si] = adj[si] * weight
            pred = _argmax(o, adj)
            b = (pred == target)
            if b:
                boosted += 1
        if down_insufficient != 1.0 and pred != orig_pred:
            deinsuff += 1
        preds.append(pred)
        out_rows.append({"id": r.get("id"), "pred": pred,
                         "p_target": round(p[si], 6), "boosted": b})
    rep = {
        "n": len(rows), "labels": labels, "target_class": target,
        "trigger": trigger, "weight": weight, "ratio": ratio,
        "down_insufficient": down_insufficient,
        "proxies": proxies, "enabled": enabled, "boosted_rows": boosted,
        "down_insufficient_changed": deinsuff,
        "note": "label-free auto calibration; guarded boost of target_class only if mean_p_target<trigger; optional suppress insufficient (down_insufficient<1); heuristic thresholds (validate per corpus)",
    }
    if all(r.get("gold") in labels for r in rows):
        macro_b, per_b = _macro_and_per_class(rows, [_argmax(r["order"], r["probs"]) for r in rows], labels)
        macro_a, per_a = _macro_and_per_class(rows, preds, labels)
        rep["macro_f1_before"] = macro_b
        rep["macro_f1_after"] = macro_a
        rep["delta_pp"] = round(100.0 * (macro_a - macro_b), 2)
        rep["per_class_before"] = per_b
        rep["per_class_after"] = per_a
    return rep, out_rows


def adjust_probs(rows, trigger=0.28, weight=2.5, ratio=0.6, down_insufficient=1.0,
                 target_class="supports"):
    """Same label-free scenario logic as `calibrate`, but returns ADJUSTED rows (renormalised
    probs) so a downstream confidence / margin pipeline sees consistent probabilities.
    Returns (adjusted_rows, info_dict)."""
    if not rows:
        raise ValueError("no rows")
    target = target_class
    proxies = _proxies(rows, target)
    enabled = proxies["mean_p_target"] < trigger
    out = []
    for r in rows:
        o = r["order"]
        si = o.index(target)
        adj = list(r["probs"])
        if down_insufficient != 1.0 and "insufficient" in o:
            adj[o.index("insufficient")] *= down_insufficient
        top = max(adj)
        if enabled and _argmax(o, adj) != target and adj[si] >= ratio * top:
            adj[si] *= weight
        tot = sum(adj) or 1.0
        nr = dict(r)
        nr["probs"] = [a / tot for a in adj]
        nr["_auto_calib"] = enabled
        out.append(nr)
    info = {"enabled": enabled, "target_class": target, "trigger": trigger,
            "weight": weight, "ratio": ratio, "down_insufficient": down_insufficient,
            **{k: proxies[k] for k in proxies}}
    return out, info


def main(argv=None):
    ap = argparse.ArgumentParser(prog="calib_auto", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--probs", required=True)
    ap.add_argument("--trigger", type=float, default=0.28)
    ap.add_argument("--weight", type=float, default=2.5)
    ap.add_argument("--ratio", type=float, default=0.6)
    ap.add_argument("--down-insufficient", type=float, default=1.0,
                    help="multiply p(insufficient) by this (<1 suppresses over-predicted insufficient); 1.0=off")
    ap.add_argument("--target-class", default="supports",
                    help="class to guarded-boost when under-predicted (default supports; e.g. refutes for Cantonese transfer)")
    ap.add_argument("--out-preds", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    rep, preds = calibrate(_load(a.probs), a.trigger, a.weight, a.ratio, a.down_insufficient,
                           a.target_class)
    if a.out_preds:
        with open(a.out_preds, "w", encoding="utf-8", newline="\n") as fh:
            for row in preds:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    if a.out:
        json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in rep.items() if k not in ("per_class_before", "per_class_after")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
