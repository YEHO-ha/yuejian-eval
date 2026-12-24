"""Reliability report for a task-stress run: calibration + selective prediction.

Accuracy alone hides the operational question: at what threshold can I auto-archive, and how much
of the remaining error gets deferred to a human? This tool answers it on any task-stress prediction
file that carries per-label `scores`, and it keeps the per-shape breakdown so a shape-specific
weakness cannot hide inside a global average.

  python tools/calib_report.py PAIRS.jsonl PREDS.jsonl [--thresholds=0.5,0.6,0.7,0.8,0.9] [--markdown]

Output (JSON):
  overall      : n, accuracy, ece (10-bin, top-1 confidence), selective accuracy at 100/90/80/70/50% coverage
  by_shape     : the same block per shape
  by_label     : accuracy and mean confidence per gold label
  policy       : per threshold -> coverage, auto_accuracy, deferred, error_deferral, refins_error_deferral
  bins         : reliability bins (count, mean confidence, empirical accuracy) for plotting

`refins_error_deferral` is the fraction of refutes<->insufficient confusions that land in the human
queue - the two classes that stay weak in tristate Chinese, so this is the number that matters.
"""
import argparse
import collections
import json
import sys

LABELS = ("supports", "refutes", "insufficient")


def _load(path):
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def _scores(row):
    s = row.get("scores")
    if isinstance(s, str):
        try:
            s = json.loads(s)
        except Exception:
            return None
    if not (isinstance(s, list) and len(s) == len(LABELS) and all(isinstance(x, (int, float)) for x in s)):
        return None
    return [float(x) for x in s]


def _order(row, scores):
    o = row.get("order")
    if isinstance(o, str):
        try:
            o = json.loads(o.replace("'", '"'))
        except Exception:
            o = None
    if isinstance(o, list) and len(o) == len(LABELS) and set(o) == set(LABELS):
        return o
    return list(LABELS)


def _rows(pairs, preds):
    pred_by_id = {p["id"]: p for p in preds}
    rows = []
    for pair in pairs:
        out = pred_by_id.get(pair["id"])
        if not out or out.get("status") != "completed":
            continue
        scores = _scores(out)
        if scores is None:
            continue
        order = _order(out, scores)
        pred = out.get("relation") or order[max(range(len(scores)), key=lambda i: scores[i])]
        rows.append({"id": pair["id"], "shape": pair.get("shape") or pair.get("task"), "lang": pair.get("lang", "?"),
                     "source": pair.get("source", "?"),
                     "gold": pair["expected"], "pred": pred, "conf": max(scores), "scores": scores, "order": order})
    return rows


def _fit_one(rows, target, grid):
    """Lowest threshold whose covered subset reaches `target` accuracy, with the widest coverage.

    Ties are broken by higher coverage, then by the lower threshold, so the answer is stable.
    Returns the best threshold, or the highest grid value when no threshold reaches the target.
    """
    best = None
    for t in grid:
        covered = [r for r in rows if r["conf"] >= t]
        if len(covered) < 5:
            continue
        acc = sum(r["pred"] == r["gold"] for r in covered) / len(covered)
        if acc >= target:
            cand = (len(covered), t)
            if best is None or cand > best[0]:
                best = (cand, t)
    if best:
        return best[1]
    return max(grid)


def fit_policy(rows, target=0.90, per_shape=True, grid=(0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.92, 0.95)):
    """Choose confidence thresholds so that auto-archived rows reach `target` accuracy.

    per_shape=True fits one threshold per shape (accuracies are close across shapes but calibration
    is not, so the same threshold buys different precision per shape); False fits a single global one.
    """
    fitted = {}
    if per_shape:
        for shape in sorted({r["shape"] for r in rows}):
            part = [r for r in rows if r["shape"] == shape]
            if part:
                fitted[shape] = _fit_one(part, target, grid)
    else:
        fitted["*"] = _fit_one(rows, target, grid)
    return {"target_accuracy": target, "per_shape": per_shape, "thresholds": fitted}


def apply_policy(rows, thresholds):
    """Route by `thresholds` (per-shape dict or {'*': t}) and report what the operator gets."""
    kept, deferred = [], []
    for r in rows:
        t = thresholds.get(r["shape"], thresholds.get("*"))
        (kept if r["conf"] >= t else deferred).append(r)
    n = len(rows)
    total_err = sum(r["pred"] != r["gold"] for r in rows)
    ri_err = sum(r["pred"] in ("refutes", "insufficient") and r["gold"] in ("refutes", "insufficient")
                 and r["pred"] != r["gold"] for r in rows)

    def share(sub, pred):
        return round(sum(1 for r in sub if pred(r)) / total_err, 4) if total_err else None

    def ri(r):
        return r["pred"] in ("refutes", "insufficient") and r["gold"] in ("refutes", "insufficient") \
            and r["pred"] != r["gold"]

    def err(r):
        return r["pred"] != r["gold"]

    return {
        "n": n,
        "coverage": round(len(kept) / n, 4) if n else None,
        "auto_accuracy": round(sum(r["pred"] == r["gold"] for r in kept) / len(kept), 4) if kept else None,
        "deferred": len(deferred),
        "error_deferral": (round(sum(1 for r in deferred if err(r)) / total_err, 4) if total_err else None),
        "refins_error_deferral": (round(sum(1 for r in deferred if ri(r)) / ri_err, 4) if ri_err else None),
        "by_shape": {shape: {
            "n": len([r for r in rows if r["shape"] == shape]),
            "threshold": thresholds.get(shape, thresholds.get("*")),
            "coverage": round(len([r for r in kept if r["shape"] == shape]) /
                              max(1, len([r for r in rows if r["shape"] == shape])), 4),
            "auto_accuracy": (round(sum(r["pred"] == r["gold"] for r in kept if r["shape"] == shape) /
                                    max(1, len([r for r in kept if r["shape"] == shape])), 4)
                              if [r for r in kept if r["shape"] == shape] else None),
        } for shape in sorted({r["shape"] for r in rows})},
    }



def _block(rows, bins=10):
    n = len(rows)
    if not n:
        return None
    acc = sum(r["pred"] == r["gold"] for r in rows) / n
    stats = [[0, 0.0, 0] for _ in range(bins)]
    conf_bins = []
    for r in rows:
        i = min(bins - 1, int(r["conf"] * bins))
        stats[i][0] += 1
        stats[i][1] += r["conf"]
        stats[i][2] += int(r["pred"] == r["gold"])
    ece = 0.0
    for i, (cnt, sum_conf, correct) in enumerate(stats):
        lo, hi = i / bins, (i + 1) / bins
        if cnt:
            ece += (cnt / n) * abs(correct / cnt - sum_conf / cnt)
            conf_bins.append({"bin": "%0.1f-%0.1f" % (lo, hi), "n": cnt,
                              "mean_conf": round(sum_conf / cnt, 4), "accuracy": round(correct / cnt, 4)})
    ordered = sorted(rows, key=lambda r: r["conf"], reverse=True)
    selective = {}
    for cov in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5):
        k = max(1, int(round(cov * n)))
        selective["%0.1f" % cov] = round(sum(r["pred"] == r["gold"] for r in ordered[:k]) / k, 4)
    return {"n": n, "accuracy": round(acc, 4), "ece": round(ece, 4),
            "mean_confidence": round(sum(r["conf"] for r in rows) / n, 4),
            "selective_by_confidence": selective, "bins": conf_bins}


def _policy(rows, thresholds):
    n = len(rows)
    total_err = sum(r["pred"] != r["gold"] for r in rows)
    ri_err = sum(r["pred"] in ("refutes", "insufficient") and r["gold"] in ("refutes", "insufficient")
                 and r["pred"] != r["gold"] for r in rows)
    out = {}
    for t in thresholds:
        covered = [r for r in rows if r["conf"] >= t]
        deferred = [r for r in rows if r["conf"] < t]
        auto = (sum(r["pred"] == r["gold"] for r in covered) / len(covered)) if covered else None
        out["%0.2f" % t] = {
            "coverage": round(len(covered) / n, 4),
            "auto_accuracy": (round(auto, 4) if auto is not None else None),
            "deferred": len(deferred),
            "error_deferral": (round(sum(r["pred"] != r["gold"] for r in deferred) / total_err, 4) if total_err else None),
            "refins_error_deferral": (round(sum(r["pred"] in ("refutes", "insufficient") and r["gold"] in ("refutes", "insufficient")
                                                and r["pred"] != r["gold"] for r in deferred) / ri_err, 4) if ri_err else None),
        }
    return {"thresholds": out, "total_errors": total_err, "refins_errors": ri_err}


def report(pairs, preds, thresholds=(0.5, 0.6, 0.7, 0.8, 0.9)):
    rows = _rows(pairs, preds)
    if not rows:
        return None
    by_shape = {}
    for shape in sorted({r["shape"] for r in rows}):
        by_shape[shape] = _block([r for r in rows if r["shape"] == shape])
    by_label = {}
    for label in LABELS:
        part = [r for r in rows if r["gold"] == label]
        if not part:
            continue
        by_label[label] = {"n": len(part),
                           "accuracy": round(sum(r["pred"] == label for r in part) / len(part), 4),
                           "mean_confidence": round(sum(r["conf"] for r in part) / len(part), 4)}
    return {"overall": _block(rows), "by_shape": by_shape, "by_label": by_label,
            "policy": _policy(rows, thresholds)}


def markdown(rep):
    o = rep["overall"]
    lines = ["### Calibration & selective prediction (n=%d)" % o["n"], "",
             "| coverage | 1.0 | 0.9 | 0.8 | 0.7 | 0.6 | 0.5 |", "|---|---|---|---|---|---|---|",
             "| accuracy | " + " | ".join("%.3f" % o["selective_by_confidence"][k]
                                           for k in ("1.0", "0.9", "0.8", "0.7", "0.6", "0.5")) + " |",
             "", "ECE **%.3f**, mean confidence %.3f, accuracy %.3f" % (o["ece"], o["mean_confidence"], o["accuracy"]),
             "", "| threshold | coverage | auto accuracy | deferred | error deferral | ref<->ins deferral |",
             "|---|---|---|---|---|---|"]
    for t, v in rep["policy"]["thresholds"].items():
        lines.append("| %s | %.3f | %s | %d | %s | %s |" % (
            t, v["coverage"],
            ("%.3f" % v["auto_accuracy"]) if v["auto_accuracy"] is not None else "-",
            v["deferred"],
            ("%.3f" % v["error_deferral"]) if v["error_deferral"] is not None else "-",
            ("%.3f" % v["refins_error_deferral"]) if v["refins_error_deferral"] is not None else "-"))
    lines += ["", "| shape | n | accuracy | ECE |", "|---|---|---|---|"]
    for shape, b in rep["by_shape"].items():
        lines.append("| %s | %d | %.3f | %.3f |" % (shape, b["n"], b["accuracy"], b["ece"]))
    return "\n".join(lines)


def markdown_fit(rep):
    fit, ev = rep["fit"], rep["eval"]
    lines = ["### Threshold fit: fit on `%s` (n=%d), eval on `%s` (n=%d), target %.2f" % (
        fit["source"], fit["n"], ev["source"], ev["n"], fit["policy"]["target_accuracy"]), "",
        "fitted thresholds: " + ", ".join("%s=%.2f" % (k, v) for k, v in fit["policy"]["thresholds"].items()),
        "", "| policy | coverage | auto accuracy | deferred | error deferral | ref<->ins deferral |",
        "|---|---|---|---|---|---|"]
    for name, key in (("per-shape (fit)", "with_per_shape_policy"), ("single global (fit)", "with_fit_global_policy")):
        v = ev[key]
        lines.append("| %s | %.3f | %s | %d | %s | %s |" % (
            name, v["coverage"], ("%.3f" % v["auto_accuracy"]) if v["auto_accuracy"] is not None else "-",
            v["deferred"],
            ("%.3f" % v["error_deferral"]) if v["error_deferral"] is not None else "-",
            ("%.3f" % v["refins_error_deferral"]) if v["refins_error_deferral"] is not None else "-"))
    lines += ["", "| shape | n | threshold | coverage | auto acc |", "|---|---|---|---|---|"]
    for shape, b in ev["with_per_shape_policy"]["by_shape"].items():
        lines.append("| %s | %d | %.2f | %.3f | %s |" % (
            shape, b["n"], b["threshold"], b["coverage"],
            ("%.3f" % b["auto_accuracy"]) if b["auto_accuracy"] is not None else "-"))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="calibration + selective prediction report for a task-stress run")
    ap.add_argument("pairs")
    ap.add_argument("preds")
    ap.add_argument("--thresholds", default="0.5,0.6,0.7,0.8,0.9")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--fit-on", metavar="SOURCE",
                    help="fit thresholds on rows whose source equals this value, then apply them to the rest")
    ap.add_argument("--eval-on", metavar="SOURCE", help="source value to evaluate the fitted policy on (default: everything else)")
    ap.add_argument("--target", type=float, default=0.90, help="target auto-archive accuracy when fitting (default .90)")
    ap.add_argument("--global-policy", action="store_true", help="also fit a single global threshold for comparison")
    args = ap.parse_args(argv[1:] if argv else sys.argv[1:])
    pairs = _load(args.pairs)
    preds = _load(args.preds)
    ths = tuple(float(x) for x in args.thresholds.split(",") if x.strip())
    if args.fit_on:
        rows = _rows(pairs, preds)
        fit = [r for r in rows if r["source"] == args.fit_on]
        ev = [r for r in rows if r["source"] == args.eval_on] if args.eval_on else \
            [r for r in rows if r["source"] != args.fit_on]
        if not fit or not ev:
            print("fit/eval split empty (sources: %s)" % sorted({r["source"] for r in rows}))
            return 2
        per = fit_policy(fit, target=args.target, per_shape=True)
        glob = fit_policy(fit, target=args.target, per_shape=False)
        rep = {"fit": {"source": args.fit_on, "n": len(fit), "policy": per,
                       "global_policy": glob, "in_sample": _block(fit)},
               "eval": {"source": args.eval_on or "rest", "n": len(ev), "out_of_sample": _block(ev),
                        "with_per_shape_policy": apply_policy(ev, per["thresholds"]),
                        "with_fit_global_policy": apply_policy(ev, glob["thresholds"])}}
        print(markdown_fit(rep) if args.markdown else json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    rep = report(pairs, preds, ths)
    if rep is None:
        print("no completed predictions with scores")
        return 2
    if args.markdown:
        print(markdown(rep))
    else:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
