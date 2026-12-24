"""threshold_transfer: is a confidence threshold stable enough to reuse, or must it be fitted per model?

Two questions a service owner actually asks:
  within(dataset): splitting one dataset into dev/holdout many times, does a dev-fitted tau (declared rule:
                   reach >=min_acc accuracy at >=min_coverage) still hold on the holdout? -> pass-rate.
  cross(datasets): fitting tau on one model/dataset, how does it behave on the others? -> transfer matrix.

All metrics reuse tools/lang_calib.py (band). Stdlib only.

Usage:
  python tools/threshold_transfer.py --probs s17=a.jsonl --probs s29=b.jsonl --probs s43=c.jsonl \
      --min-acc 0.90 --min-coverage 0.20 --splits 20 --out tt.json
"""
import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lang_calib as lc  # noqa: E402

DEFAULT_TAUS = (0.60, 0.70, 0.75, 0.80, 0.85, 0.90, 0.92, 0.95, 0.97)


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def fit_tau(rows, min_acc=0.90, min_coverage=0.20, min_n=5, taus=DEFAULT_TAUS):
    """Pick the highest-coverage tau whose band meets the declared accuracy AND coverage floors; None if none."""
    best = None
    for t in taus:
        b = lc.band(rows, t)
        if b["auto_acc"] is None or b["auto_n"] < min_n:
            continue
        if b["auto_acc"] >= min_acc and b["coverage"] >= min_coverage:
            if best is None or b["coverage"] > best["coverage"]:
                best = b
    return best


def _apply(rows, tau):
    b = lc.band(rows, tau)
    return b


def within(rows, min_acc=0.90, min_coverage=0.20, splits=20, dev_frac=0.6, seed=7, min_n=5):
    """Repeated dev/holdout splits within one dataset: does the dev-fitted tau hold on the holdout?"""
    n = len(rows)
    if n < 4:
        return {"n": n, "splits": 0, "note": "too few rows"}
    rnd = random.Random(seed)
    passes = 0
    hold_accs, hold_covs, taus = [], [], []
    used = 0
    for _ in range(splits):
        idx = list(range(n))
        rnd.shuffle(idx)
        k = max(2, int(round(dev_frac * n)))
        dev = [rows[i] for i in idx[:k]]
        hold = [rows[i] for i in idx[k:]]
        if not hold:
            continue
        chosen = fit_tau(dev, min_acc, min_coverage, min_n)
        used += 1
        if chosen is None:
            continue
        taus.append(chosen["tau"])
        a = _apply(hold, chosen["tau"])
        if a["auto_acc"] is None:
            continue
        hold_accs.append(a["auto_acc"])
        hold_covs.append(a["coverage"])
        if a["auto_acc"] >= min_acc:
            passes += 1
    return {
        "n": n, "splits": used,
        "fit_rate": round(len(taus) / used, 4) if used else None,
        "holdout_pass_rate": round(passes / used, 4) if used else None,
        "mean_holdout_acc": round(sum(hold_accs) / len(hold_accs), 4) if hold_accs else None,
        "mean_holdout_coverage": round(sum(hold_covs) / len(hold_covs), 4) if hold_covs else None,
        "median_tau": round(sorted(taus)[len(taus) // 2], 4) if taus else None,
    }


def cross(datasets, min_acc=0.90, min_coverage=0.20, min_n=5, taus=DEFAULT_TAUS):
    """Fit tau on each dataset's full data; evaluate it on every dataset -> transfer matrix."""
    fits = {name: fit_tau(rows, min_acc, min_coverage, min_n, taus) for name, rows in datasets.items()}
    matrix = {}
    for src, chosen in fits.items():
        row = {}
        if chosen is None:
            row["_fit"] = None
            matrix[src] = row
            continue
        for dst, rows in datasets.items():
            b = _apply(rows, chosen["tau"])
            row[dst] = {"coverage": b["coverage"], "auto_acc": b["auto_acc"],
                        "pass": bool(b["auto_acc"] is not None and b["auto_acc"] >= min_acc)}
        matrix[src] = {"fit_tau": chosen["tau"], **row}
    return {"rule": {"min_acc": min_acc, "min_coverage": min_coverage}, "matrix": matrix}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Within-dataset and cross-dataset confidence-threshold transfer.")
    ap.add_argument("--probs", action="append", required=True, help="name=path (repeatable)")
    ap.add_argument("--min-acc", type=float, default=0.90)
    ap.add_argument("--min-coverage", type=float, default=0.20)
    ap.add_argument("--splits", type=int, default=20)
    ap.add_argument("--dev-frac", type=float, default=0.6)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=None)
    ns = ap.parse_args(argv)
    datasets = {}
    for spec in ns.probs:
        if "=" not in spec:
            raise SystemExit("--probs must be name=path, got %r" % spec)
        name, path = spec.split("=", 1)
        datasets[name] = _load(path)
    rep = {
        "rule": {"min_acc": ns.min_acc, "min_coverage": ns.min_coverage},
        "within": {name: within(rows, ns.min_acc, ns.min_coverage, ns.splits, ns.dev_frac, ns.seed)
                   for name, rows in datasets.items()},
        "cross": cross(datasets, ns.min_acc, ns.min_coverage),
    }
    if ns.out:
        with open(ns.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    print(json.dumps(rep["within"], ensure_ascii=False, indent=2))
    print(json.dumps(rep["cross"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
