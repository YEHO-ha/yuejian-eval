"""abstain_audit: is a three-class gain real, or just a model that learned to abstain?

Adding an `insufficient` (abstain) action creates a classic trap: macro-F1 can climb purely because the model
started abstaining, while the underlying supports/refutes discrimination quietly rots. So report both views:

  three_class  what the deployment actually sees (argmax over all classes -> acc, macro-F1, per-class F1, coverage)
  two_way      the same rows with abstention removed: restrict to rows whose gold is supports/refutes, renormalise
               over supports/refutes and take the argmax. This is the "did I keep the two-way skill" view.

With `--baseline` it also runs a paired McNemar (exact binomial, two-sided) on both views, so a reviewer can see
whether an apparent gain/loss survives pairing on the same items.

Honest framing: `two_way` is a *diagnostic*, never a headline. The headline stays three_class macro-F1, which is
what the user experiences; two_way answers "and did the thing it could already do get worse?".

Usage:
  python tools/abstain_audit.py --probs new.jsonl --baseline old.jsonl --out audit.json
  python tools/abstain_audit.py --probs new.jsonl --fail-on-two-way-drop 2.0   # percent points, requires significance

Exit codes: 0 ok, 1 the requested regression gate fired, 2 unusable input.
"""
import argparse
import json
import math
import sys
from fractions import Fraction

try:  # installed package
    from .compare_models import score
except ImportError:  # source checkout / unittest
    try:
        from tools.compare_models import score
    except ImportError:  # direct script
        from compare_models import score


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _pred(row, mode="argmax"):
    order, probs = row.get("order"), row.get("probs")
    if not order or not probs:
        return None
    pairs = list(zip(order, probs))
    if mode == "binary":
        d = dict(pairs)
        if "supports" not in d or "refutes" not in d:
            return None
        total = d["supports"] + d["refutes"]
        if total <= 0:
            return None
        return "supports" if d["supports"] / total >= d["refutes"] / total else "refutes"
    return max(pairs, key=lambda kv: kv[1])[0]


def three_class(rows):
    scored = [r for r in rows if _pred(r) is not None]
    rep = score(scored, mode="argmax")
    per_class = {}
    for label in ("supports", "refutes", "insufficient"):
        tp = sum(1 for r in scored if _pred(r) == label and r.get("gold") == label)
        fp = sum(1 for r in scored if _pred(r) == label and r.get("gold") != label)
        fn = sum(1 for r in scored if _pred(r) != label and r.get("gold") == label)
        if tp == 0:
            per_class[label] = {"precision": 0.0, "recall": 0.0, "f1": 0.0}
            continue
        p = tp / float(tp + fp)
        rc = tp / float(tp + fn)
        per_class[label] = {"precision": round(p, 4), "recall": round(rc, 4), "f1": round(2 * p * rc / (p + rc), 4)}
    return {"n": rep.get("n", len(scored)), "acc": rep.get("acc"), "macro_f1": rep.get("macro_f1"),
            "coverage": rep.get("coverage"), "auto_acc": rep.get("auto_acc"), "per_class": per_class}


def two_way(rows):
    """Abstention removed: only rows whose gold is supports/refutes, renormalised over those two classes."""
    sub = [r for r in rows if r.get("gold") in ("supports", "refutes") and _pred(r, "binary") is not None]
    if not sub:
        return {"n": 0, "acc": None, "macro_f1": None, "note": "no rows with supports/refutes gold"}
    rep = score(sub, mode="binary")
    ok = sum(1 for r in sub if _pred(r, "binary") == r["gold"])
    f1s = []
    for label in ("supports", "refutes"):
        tp = sum(1 for r in sub if _pred(r, "binary") == label and r["gold"] == label)
        fp = sum(1 for r in sub if _pred(r, "binary") == label and r["gold"] != label)
        fn = sum(1 for r in sub if _pred(r, "binary") != label and r["gold"] == label)
        if tp == 0:
            f1s.append(0.0)
            continue
        p = tp / float(tp + fp)
        rc = tp / float(tp + fn)
        f1s.append(2 * p * rc / (p + rc))
    return {"n": len(sub), "acc": round(ok / float(len(sub)), 4),
            "macro_f1": round(sum(f1s) / len(f1s), 4), "binary_rep": rep}


def _mcnemar(pairs):
    """pairs: list of (baseline_correct, new_correct).

    Returns (b, c, p) in the usual McNemar naming: b = baseline-only correct (a regression),
    c = new-only correct (an improvement)."""
    b = c = 0
    for base_ok, new_ok in pairs:
        if base_ok and not new_ok:
            b += 1
        elif new_ok and not base_ok:
            c += 1
    n = b + c
    if n == 0:
        return b, c, 1.0
    k = min(b, c)
    num = 2 * sum(math.comb(n, i) for i in range(k + 1))
    return b, c, float(min(Fraction(1), Fraction(num, 2 ** n)))


def compare(baseline_rows, new_rows):
    base = {r["id"]: r for r in baseline_rows if "id" in r}
    new = {r["id"]: r for r in new_rows if "id" in r}
    shared = [i for i in base if i in new]
    pairs3, pairs2 = [], []
    for i in shared:
        a, b = base[i], new[i]
        pa, pb = _pred(a), _pred(b)
        if pa is None or pb is None:
            continue
        pairs3.append((pa == a.get("gold"), pb == b.get("gold")))
        qa, qb = _pred(a, "binary"), _pred(b, "binary")
        if a.get("gold") in ("supports", "refutes") and qa is not None and qb is not None:
            pairs2.append((qa == a.get("gold"), qb == b.get("gold")))
    b3, c3, p3 = _mcnemar(pairs3)
    b2, c2, p2 = _mcnemar(pairs2)
    return {"shared": len(shared),
            "three_class": {"b_baseline_only": b3, "c_new_only": c3, "p": round(p3, 4)},
            "two_way": {"b_baseline_only": b2, "c_new_only": c2, "p": round(p2, 4)}}


def audit(rows, baseline=None):
    if not rows:
        raise ValueError("no rows")
    out = {"three_class": three_class(rows), "two_way": two_way(rows),
           "note": "two_way is a diagnostic with abstention removed; the headline stays three_class macro-F1"}
    if baseline is not None:
        if not baseline:
            raise ValueError("empty baseline")
        out["baseline_three_class"] = three_class(baseline)
        out["baseline_two_way"] = two_way(baseline)
        out["paired"] = compare(baseline, rows)
        tw, bw = out["two_way"], out["baseline_two_way"]
        if tw.get("acc") is not None and bw.get("acc") is not None:
            out["two_way"]["delta_vs_baseline"] = round(tw["acc"] - bw["acc"], 4)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--probs", required=True, help="probability dump: {id, order, probs, gold}")
    ap.add_argument("--baseline", help="optional older dump for paired comparison")
    ap.add_argument("--fail-on-two-way-drop", type=float, default=None, metavar="PP",
                    help="exit 1 when two-way accuracy fell by more than PP percentage points AND p<0.05")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    try:
        rows = load(args.probs)
        baseline = load(args.baseline) if args.baseline else None
        res = audit(rows, baseline)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    text = json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    print(text)
    if args.fail_on_two_way_drop is not None and baseline is not None:
        delta = res["two_way"].get("delta_vs_baseline")
        p = res.get("paired", {}).get("two_way", {}).get("p", 1.0)
        if delta is not None and -100 * delta > args.fail_on_two_way_drop and p < 0.05:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
