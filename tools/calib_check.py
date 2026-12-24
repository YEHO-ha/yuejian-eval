"""calib_check: one-command calibration + selective-prediction diagnostic with a ship/hold verdict.

Given a prob dump ({id,gold,order,probs}) this reports, in one pass:
  - accuracy, ECE(10-bin),
  - risk-coverage / AURC (how well confidence isolates mistakes),
  - a confidence-threshold sweep (coverage, auto_acc at each tau),
  - cross-validated temperature scaling (honest ECE and AURC before/after),
  - a DECLARED-RULE verdict: ship an auto-archive rule only if some tau reaches
    `--min-coverage` coverage at `--min-acc` accuracy on THIS dump; otherwise say so
    and show the best available band instead of silently picking one.

Note: temperature scaling fixes ECE but does not necessarily improve selective ranking (AURC),
so the verdict is based on the confidence threshold sweep, not on post-temperature ECE.

Usage:
  python tools/calib_check.py --probs p.jsonl --min-acc 0.90 --min-coverage 0.2 --out report.json
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lang_calib as lc  # noqa: E402

DEFAULT_TAUS = (0.80, 0.85, 0.90, 0.92, 0.95, 0.97)


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    for i, r in enumerate(rows):
        for k in ("gold", "order", "probs"):
            if k not in r:
                raise ValueError("row %d missing field %r" % (i, k))
        if len(r["probs"]) != len(r["order"]) or r["gold"] not in r["order"]:
            raise ValueError("row %d: probs/order length mismatch or gold not in order" % i)
    return rows


def evaluate(rows, min_acc=0.90, min_coverage=0.2, taus=DEFAULT_TAUS, folds=5, bins=10):
    if not rows:
        raise ValueError("no rows")
    sweep = [lc.band(rows, t) for t in taus]
    qualifying = [s for s in sweep if s["auto_acc"] is not None
                  and s["auto_acc"] >= min_acc and s["coverage"] >= min_coverage]
    rc = lc.risk_coverage(rows)
    rep = {
        "n": len(rows),
        "acc": lc.accuracy(rows),
        "ece10": lc.ece(rows, bins),
        "aurc": rc["aurc"],
        "base_error": round(1.0 - rc["base_acc"], 4),
        "rule": {"min_acc": min_acc, "min_coverage": min_coverage},
        "sweep": sweep,
        "temperature_cv": lc.temperature_cv(rows, folds=folds, bins=bins),
    }
    if qualifying:
        chosen = max(qualifying, key=lambda s: s["coverage"])
        rep["ship"] = True
        rep["chosen"] = chosen
        rep["best_available"] = chosen
        rep["verdict"] = ("SHIP auto-archive at tau=%.2f: coverage %.4f at auto_acc %.4f "
                          "(rule: >=%.2f acc, >=%.2f coverage)" % (
                              chosen["tau"], chosen["coverage"], chosen["auto_acc"], min_acc, min_coverage))
    else:
        cands = [s for s in sweep if s["auto_acc"] is not None]
        best = max(cands, key=lambda s: (s["auto_acc"], s["coverage"])) if cands else None
        rep["ship"] = False
        rep["chosen"] = None
        rep["best_available"] = best
        rep["verdict"] = ("DO NOT ship: no tau reaches %.2f accuracy at >=%.2f coverage on this dump"
                          % (min_acc, min_coverage)
                          + (" (best available: tau=%.2f cov %.4f acc %s)" % (
                              best["tau"], best["coverage"], best["auto_acc"]) if best else ""))
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description="Calibration + selective-prediction diagnostic with a ship/hold verdict.")
    ap.add_argument("--probs", required=True)
    ap.add_argument("--min-acc", type=float, default=0.90)
    ap.add_argument("--min-coverage", type=float, default=0.20)
    ap.add_argument("--taus", default=None, help="comma separated; default 0.80..0.97")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--out", default=None)
    ns = ap.parse_args(argv)
    taus = tuple(float(x) for x in ns.taus.split(",")) if ns.taus else DEFAULT_TAUS
    rep = evaluate(_load(ns.probs), ns.min_acc, ns.min_coverage, taus, ns.folds, ns.bins)
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    summ = {k: rep[k] for k in ("n", "acc", "ece10", "aurc", "base_error", "ship", "verdict")}
    summ["chosen"] = rep.get("chosen")
    summ["temperature_cv"] = {k: rep["temperature_cv"][k] for k in
                              ("median_T", "ece_before", "ece_after", "aurc_before", "aurc_after")}
    print(json.dumps(summ, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
