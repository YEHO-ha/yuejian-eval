"""Generic torch-free version-regression comparison for two prediction runs.

Each prediction JSONL row: {id, predicted, gold[, policy]}. Reports accuracy, macro-F1 and
per-sample transitions (kept / fixed / regressed / persistent), optionally per policy, and exits
non-zero if the new run regresses (more regressed than fixed, or accuracy drop beyond --tol).

Usage: python tools/version_regression.py --base a.jsonl --new b.jsonl [--out report.json]
"""
import argparse
import json
import sys

LABELS = ("supports", "refutes", "insufficient")


def load(p):
    # Accept BOTH decoded rows {id,predicted,gold} and raw model probability dumps {id,order,probs,gold?}.
    # Probability rows are decoded (argmax) via preds_normalize so a model's raw output can feed a
    # version regression without a hand-written conversion. Already-decoded rows pass through unchanged.
    try:  # installed package / source checkout
        from .preds_normalize import decode_row
    except ImportError:
        try:
            from tools.preds_normalize import decode_row
        except ImportError:
            from preds_normalize import decode_row
    rows = {}
    with open(p, encoding="utf-8") as fh:
        for x in fh:
            if not x.strip():
                continue
            r = json.loads(x)
            if r.get("predicted") is None and r.get("order") and r.get("probs"):
                r = decode_row(r)
            rows[r["id"]] = r
    return rows


def macro(rows):
    tot = 0.0
    present = 0
    for l in LABELS:
        tp = sum(1 for r in rows if r["gold"] == l and r["predicted"] == l)
        fp = sum(1 for r in rows if r["gold"] != l and r["predicted"] == l)
        fn = sum(1 for r in rows if r["gold"] == l and r["predicted"] != l)
        if any(r["gold"] == l for r in rows):
            present += 1
            P = tp / (tp + fp) if tp + fp else 0
            R = tp / (tp + fn) if tp + fn else 0
            tot += 2 * P * R / (P + R) if P + R else 0
    return round(tot / present, 4) if present else 0.0


def acc(rows):
    return round(sum(1 for r in rows if r["predicted"] == r["gold"]) / len(rows), 4) if rows else 0.0


def compare(base, new):
    ids = [i for i in base if i in new]
    b = [base[i] for i in ids]
    n = [new[i] for i in ids]
    trans = {"kept": 0, "fixed": 0, "regressed": 0, "persistent": 0}
    for bi, ni in zip(b, n):
        bc = bi["predicted"] == bi["gold"]
        nc = ni["predicted"] == ni["gold"]
        if bc and nc:
            trans["kept"] += 1
        elif not bc and nc:
            trans["fixed"] += 1
        elif bc and not nc:
            trans["regressed"] += 1
        else:
            trans["persistent"] += 1
    out = {"n": len(ids), "base_acc": acc(b), "new_acc": acc(n),
           "base_macro": macro(b), "new_macro": macro(n),
           "transitions": trans}
    policies = sorted({r.get("policy") for r in n if r.get("policy")})
    if policies:
        out["per_policy"] = {}
        for pol in policies:
            bp = [x for x, y in zip(b, n) if y.get("policy") == pol]
            np_ = [y for y in n if y.get("policy") == pol]
            out["per_policy"][pol] = {"n": len(np_), "base_acc": acc(bp), "new_acc": acc(np_)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Version-regression comparison of two prediction runs.")
    ap.add_argument("--base", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--out")
    ap.add_argument("--tol", type=float, default=0.0, help="max allowed accuracy drop")
    a = ap.parse_args(argv)
    rep = compare(load(a.base), load(a.new))
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    t = rep["transitions"]
    regress = (t["regressed"] > t["fixed"]) or (rep["new_acc"] < rep["base_acc"] - a.tol)
    return 2 if regress else 0


if __name__ == "__main__":
    sys.exit(main())
