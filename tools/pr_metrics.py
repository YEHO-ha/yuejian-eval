"""pr_metrics: ranking / selective metrics that report AP **together with** equal-FPR F1.

Why this exists (real need, not a vanity tool):

* The workbench README's Scope row promises "average precision where available" but the core was missing a
  general row-level AP - only `tools/span_calib.py` had a private character-level `_ap`. That left a documented
  gap ("AP 待开发").
* The project's own evaluation discipline is that **AP must always be reported alongside an equal-false-alarm-rate
  F1** - a bare accuracy or a bare "best F1" is misleading because it hides the false-alarm budget. Tuning a
  threshold to the "best F1" point quietly buys recall with false alarms; the honest number is "the F1 you get
  at a fixed FPR you can afford".

So this tool takes the standard probability dump (`{id, order, probs, gold}`) and, for one positive class
(`--positive`) or every class one-vs-rest (`--macro`), reports:

  AP                       average precision (area under the step PR curve; equals sklearn average_precision_score)
  best-F1 point           the unconstrained best F1 and **the FPR you pay for it** (so you see the cost)
  equal-FPR F1            the max F1 whose FPR stays <= --fpr (default 0.05), with the threshold and achieved FPR

Usage:
  python tools/pr_metrics.py --probs preds.jsonl --positive hallucinated
  python tools/pr_metrics.py --probs preds.jsonl --macro --fpr 0.05 --fpr 0.10 --out metrics.json
  python tools/pr_metrics.py --probs preds.jsonl --positive refutes --fail-on-ap-below 0.80   # exit 1 if AP < .80

Exit codes: 0 ok, 1 a requested gate fired, 2 unusable input.

Denominators: an undefined value (no positives -> AP; no negatives -> FPR/equal-FPR) is reported as **null**,
never silently 0.0. Rows without a usable `order`+`probs` are skipped and counted, not dropped silently.
"""
import argparse
import json
import sys


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def score_for(row, positive):
    """Probability of `positive` for this row, or None if the row has no usable order/probs or lacks the class."""
    order, probs = row.get("order"), row.get("probs")
    if not order or not probs or len(order) != len(probs) or positive not in order:
        return None
    return float(probs[order.index(positive)])


def _pairs(rows, positive):
    scores, labels, skipped = [], [], 0
    for r in rows:
        s = score_for(r, positive)
        if s is None:
            skipped += 1
            continue
        scores.append(s)
        labels.append(1 if r.get("gold") == positive else 0)
    return scores, labels, skipped


def pr_points(scores, labels):
    """Precision/recall/F1/FPR evaluated at every distinct score threshold (descending).

    Threshold-grouped so ties are handled the way sklearn's precision_recall_curve does. FPR is None when the
    set contains no negatives (undefined false-positive rate).
    """
    total_pos = sum(labels)
    total_neg = len(labels) - total_pos
    pairs = sorted(zip(scores, labels), key=lambda t: t[0], reverse=True)
    thresholds = sorted(set(scores), reverse=True)
    pts = []
    for thr in thresholds:
        tp = sum(1 for s, y in pairs if s >= thr and y == 1)
        fp = sum(1 for s, y in pairs if s >= thr and y == 0)
        precision = tp / float(tp + fp) if (tp + fp) else 0.0
        recall = tp / float(total_pos) if total_pos else None
        fpr = fp / float(total_neg) if total_neg else None
        f1 = (2 * precision * recall / (precision + recall)
              if recall and (precision + recall) else 0.0)
        pts.append({"threshold": thr, "tp": tp, "fp": fp, "precision": precision,
                    "recall": recall, "f1": f1, "fpr": fpr})
    return pts, total_pos, total_neg


def average_precision(points, total_pos):
    """Step-interpolated AP == sklearn average_precision_score: sum_i (R_i - R_{i-1}) * P_i."""
    if not total_pos:
        return None
    ap, prev_r = 0.0, 0.0
    for p in points:  # already descending threshold
        r = p["recall"]
        ap += (r - prev_r) * p["precision"]
        prev_r = r
    return ap


def best_f1_point(points):
    cand = [p for p in points if p["recall"] is not None]
    if not cand:
        return None
    return max(cand, key=lambda p: (p["f1"], p["recall"], p["threshold"]))


def equal_fpr_point(points, target):
    """Max-F1 point whose FPR <= target. If no point qualifies, return the min-FPR point with exceeded=True."""
    defined = [p for p in points if p["fpr"] is not None and p["recall"] is not None]
    if not defined:
        return None
    ok = [p for p in defined if p["fpr"] <= target]
    if ok:
        p = max(ok, key=lambda q: (q["f1"], -q["fpr"], q["threshold"]))
        return dict(p, exceeded=False)
    p = min(defined, key=lambda q: (q["fpr"], q["threshold"]))
    return dict(p, exceeded=True)


def _round(p):
    if p is None:
        return None
    return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in p.items()}


def binary_metrics(rows, positive, fpr_targets):
    scores, labels, skipped = _pairs(rows, positive)
    if not scores:
        return {"positive": positive, "n": 0, "skipped_no_probs": skipped, "ap": None,
                "best_f1": None, "equal_fpr": {}}
    points, total_pos, total_neg = pr_points(scores, labels)
    ap = average_precision(points, total_pos)
    bf = best_f1_point(points)
    eq = {("%.4g" % t): _round(equal_fpr_point(points, t)) for t in fpr_targets}
    return {
        "positive": positive,
        "n": len(scores),
        "positives": total_pos,
        "negatives": total_neg,
        "skipped_no_probs": skipped,
        "ap": None if ap is None else round(ap, 6),
        "best_f1": _round(bf),
        "equal_fpr": eq,
        "curve_points": len(points),
    }


def macro_metrics(rows, fpr_targets):
    classes = sorted({r.get("gold") for r in rows if r.get("order") and r.get("probs")})
    per_class, usable_ap, usable_eq = {}, [], {("%.4g" % t): [] for t in fpr_targets}
    for c in classes:
        m = binary_metrics(rows, c, fpr_targets)
        per_class[c] = m
        if m["ap"] is not None:
            usable_ap.append(m["ap"])
        for t in fpr_targets:
            key = "%.4g" % t
            ep = m["equal_fpr"].get(key)
            if ep is not None and ep.get("f1") is not None:
                usable_eq[key].append(ep["f1"])
    macro = {
        "classes": classes,
        "macro_ap": round(sum(usable_ap) / len(usable_ap), 6) if usable_ap else None,
        "macro_equal_fpr_f1": {k: (round(sum(v) / len(v), 6) if v else None) for k, v in usable_eq.items()},
        "ap_classes_used": len(usable_ap),
    }
    return {"per_class": per_class, "macro": macro}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Row-level average precision + equal-FPR F1 (AP is never reported alone).")
    ap.add_argument("--probs", required=True, help="jsonl with id/gold/order/probs")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--positive", help="one-vs-rest metric for this class (binary detection)")
    g.add_argument("--macro", action="store_true", help="one-vs-rest for every class in the dump, then macro-average")
    ap.add_argument("--fpr", type=float, action="append", default=None,
                    help="false-alarm-rate budget(s) for the equal-FPR F1 (default 0.05; repeatable)")
    ap.add_argument("--fail-on-ap-below", type=float, default=None,
                    help="exit 1 when AP (binary) or macro AP (--macro) is below this")
    ap.add_argument("--fail-on-eq-fpr-f1-below", type=float, default=None,
                    help="exit 1 when the equal-FPR F1 at the FIRST --fpr budget is below this")
    ap.add_argument("--out", help="write the full JSON report here")
    args = ap.parse_args(argv)

    fpr_targets = args.fpr if args.fpr else [0.05]
    try:
        rows = load(args.probs)
    except OSError as exc:
        print("ERROR: cannot read --probs: %s" % exc, file=sys.stderr)
        return 2
    if not rows:
        print("ERROR: --probs is empty", file=sys.stderr)
        return 2

    if args.macro:
        rep = macro_metrics(rows, fpr_targets)
        head_ap = rep["macro"]["macro_ap"]
        print("macro over %d classes: AP=%s | equal-FPR F1 %s (classes used for AP=%d)"
              % (len(rep["macro"]["classes"]), "-" if head_ap is None else "%.4f" % head_ap,
                 {k: (None if v is None else round(v, 4)) for k, v in rep["macro"]["macro_equal_fpr_f1"].items()},
                 rep["macro"]["ap_classes_used"]))
        for c, m in rep["per_class"].items():
            if m["ap"] is None and m["n"] == 0:
                print("  %-13s n=0 skipped" % c)
                continue
            print("  %-13s n=%-4d pos=%-4d AP=%s bestF1=%s@FPR=%s"
                  % (c, m["n"], m["positives"], "-" if m["ap"] is None else "%.4f" % m["ap"],
                     "-" if not m["best_f1"] else "%.4f" % m["best_f1"]["f1"],
                     "-" if not m["best_f1"] or m["best_f1"]["fpr"] is None else "%.3f" % m["best_f1"]["fpr"]))
            for key, ep in m["equal_fpr"].items():
                if ep is None:
                    print("      FPR<=%-5s n/a" % key)
                else:
                    print("      FPR<=%-5s F1=%.4f P=%.4f R=%.4f achievedFPR=%.4f%s"
                          % (key, ep["f1"], ep["precision"], ep["recall"],
                             ep["fpr"] if ep["fpr"] is not None else -1, " (EXCEEDED)" if ep["exceeded"] else ""))
        gate_ap = head_ap
        first_key = "%.4g" % fpr_targets[0]
        gate_eq = rep["macro"]["macro_equal_fpr_f1"].get(first_key)
    else:
        if not args.positive:
            print("ERROR: give --positive CLASS or --macro", file=sys.stderr)
            return 2
        rep = binary_metrics(rows, args.positive, fpr_targets)
        if rep["n"] == 0:
            print("ERROR: no rows carried a prob for class %r" % args.positive, file=sys.stderr)
            return 2
        print("positive=%s n=%d pos=%d neg=%d skipped_no_probs=%d AP=%s"
              % (rep["positive"], rep["n"], rep["positives"], rep["negatives"], rep["skipped_no_probs"],
                 "-" if rep["ap"] is None else "%.4f" % rep["ap"]))
        if rep["best_f1"]:
            bf = rep["best_f1"]
            print("  best-F1 %.4f (P=%.4f R=%.4f) at FPR=%s  <- what you pay in false alarms"
                  % (bf["f1"], bf["precision"], bf["recall"],
                     "-" if bf["fpr"] is None else "%.4f" % bf["fpr"]))
        for key, ep in rep["equal_fpr"].items():
            if ep is None:
                print("  equal-FPR F1 @ FPR<=%s : n/a (no negatives)" % key); continue
            print("  equal-FPR F1 @ FPR<=%s : F1=%.4f P=%.4f R=%.4f achievedFPR=%.4f%s"
                  % (key, ep["f1"], ep["precision"], ep["recall"],
                     ep["fpr"] if ep["fpr"] is not None else -1, " (EXCEEDED)" if ep["exceeded"] else ""))
        gate_ap = rep["ap"]
        first_key = "%.4g" % fpr_targets[0]
        ep = rep["equal_fpr"].get(first_key)
        gate_eq = None if ep is None else ep["f1"]

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
        print("wrote %s" % args.out)

    fired = False
    if args.fail_on_ap_below is not None:
        if gate_ap is None or gate_ap < args.fail_on_ap_below:
            print("GATE FIRED: AP %s < %.4f" % ("n/a" if gate_ap is None else "%.4f" % gate_ap,
                                                args.fail_on_ap_below), file=sys.stderr)
            fired = True
    if args.fail_on_eq_fpr_f1_below is not None:
        if gate_eq is None or gate_eq < args.fail_on_eq_fpr_f1_below:
            print("GATE FIRED: equal-FPR F1 %s < %.4f"
                  % ("n/a" if gate_eq is None else "%.4f" % gate_eq, args.fail_on_eq_fpr_f1_below), file=sys.stderr)
            fired = True
    return 1 if fired else 0


if __name__ == "__main__":
    sys.exit(main())
