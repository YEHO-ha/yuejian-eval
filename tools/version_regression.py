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


def load(p, gold_map=None):
    # Accept BOTH decoded rows {id,predicted,gold} and raw model probability dumps {id,order,probs,gold?}.
    # Probability rows are decoded (argmax) via preds_normalize so a model's raw output can feed a
    # version regression without a hand-written conversion. Already-decoded rows pass through unchanged.
    # Also accept a workbench run row {id,status,relation,...} (as produced by real_backend_check): a
    # completed row's `relation` is used as `predicted`; gold is filled from `gold_map` (--samples).
    try:  # installed package / source checkout
        from .preds_normalize import decode_row
    except ImportError:
        try:
            from tools.preds_normalize import decode_row
        except ImportError:
            from preds_normalize import decode_row
    rows = {}
    with open(p, encoding="utf-8-sig") as fh:
        for x in fh:
            if not x.strip():
                continue
            r = json.loads(x)
            if r.get("predicted") is None and r.get("order") and r.get("probs"):
                r = decode_row(r)
            if r.get("predicted") is None and r.get("relation") and r.get("status", "completed") == "completed":
                r = dict(r)
                r["predicted"] = r["relation"]
            if gold_map is not None and not r.get("gold") and r.get("id") in gold_map:
                r = dict(r)
                r["gold"] = gold_map[r["id"]]
            rows[r["id"]] = r
    return rows


def load_gold_samples(path):
    """Read gold relations from a workbench samples file: {id, reference:{relation}} -> {id: relation}."""
    gold = {}
    with open(path, encoding="utf-8-sig") as fh:
        for x in fh:
            if not x.strip():
                continue
            r = json.loads(x)
            ref = r.get("reference") or {}
            gold[r["id"]] = ref.get("relation") or r.get("gold") or r.get("expected")
    return gold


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
           "transitions": trans,
           "coverage": {"base_rows": len(base), "new_rows": len(new), "common_ids": len(ids),
                        "base_only": len([i for i in base if i not in new]),
                        "new_only": len([i for i in new if i not in base]),
                        "ids_identical": set(base) == set(new)}}
    policies = sorted({r.get("policy") for r in n if r.get("policy")})
    if policies:
        out["per_policy"] = {}
        for pol in policies:
            bp = [x for x, y in zip(b, n) if y.get("policy") == pol]
            np_ = [y for y in n if y.get("policy") == pol]
            row = {"n": len(np_), "base_acc": acc(bp), "new_acc": acc(np_)}
            if row["base_acc"] is not None and row["new_acc"] is not None:
                row["delta"] = round(row["new_acc"] - row["base_acc"], 4)
            out["per_policy"][pol] = row
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Version-regression comparison of two prediction runs.")
    ap.add_argument("--base", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--samples", default=None,
                    help="workbench samples file to supply gold when the preds are run rows {id,status,relation}")
    ap.add_argument("--out")
    ap.add_argument("--tol", type=float, default=0.0, help="max allowed accuracy drop")
    ap.add_argument("--allow-partial", action="store_true",
                    help="compare even when the two runs do not cover the same ids (deltas are then not comparable)")
    a = ap.parse_args(argv)
    gold_map = load_gold_samples(a.samples) if a.samples else None
    base, new = load(a.base, gold_map), load(a.new, gold_map)
    rep = compare(base, new)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if not rep["coverage"]["ids_identical"] and not a.allow_partial:
        # A delta between runs evaluated on different item sets is meaningless: refuse by default.
        sys.stderr.write(
            "version_regression: id sets differ (base_only=%d, new_only=%d, common=%d). "
            "Fix the slice or pass --allow-partial to compare on the intersection anyway.\n"
            % (rep["coverage"]["base_only"], rep["coverage"]["new_only"], rep["coverage"]["common_ids"]))
        return 3
    t = rep["transitions"]
    regress = (t["regressed"] > t["fixed"]) or (rep["new_acc"] < rep["base_acc"] - a.tol)
    return 2 if regress else 0


if __name__ == "__main__":
    sys.exit(main())
