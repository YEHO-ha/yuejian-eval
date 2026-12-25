"""Align multiple prediction branches on the SAME reference/task and give a paired McNemar net-fix /
net-harm verdict.

IMPORTANT denominator policy (P0): the paired verdict must NOT quietly take "rows every branch happened to
cover" and present that as a system metric. Instead this tool now:
  - reports per-branch COVERAGE vs gold (covered / missing / extra ids),
  - reports a **full-denominator accuracy** (`metrics_full`) where a gold row with no prediction counts as
    WRONG (not silently excluded),
  - keeps the intersection accuracy/`n` and paired McNemar strictly as a PAIRED DIAGNOSTIC (labelled), and
  - flags `coverage_ok` and emits `warnings` when branches cover different id sets.

Duplicate ids in any input are rejected (a silent last-wins would corrupt the denominator).

Inputs:
  --gold   gold.jsonl   each line {"id":..., "relation": <label>}   (or "gold"/"label"/"expected")
  --branch NAME=preds.jsonl  (repeatable) each line {"id":..., "pred": <label>}

CLI:
  python tools/branch_align.py --gold gold.jsonl --branch base=preds_base.jsonl --branch sel=preds_sel.jsonl
  # add --strict to exit non-zero when branches do not all cover the full gold id set
"""
import argparse
import json
import math
import sys


def _rel(row):
    for k in ("relation", "gold", "label", "expected"):
        if row.get(k) is not None:
            return row[k]
    return None


def _load_map(path, valfn):
    out = {}
    with open(path, encoding="utf-8-sig") as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            r = json.loads(line)
            key = r["id"]
            if key in out:
                raise ValueError("%s:%d: duplicate id %r" % (path, number, key))
            out[key] = valfn(r)
    return out


def load_gold(path):
    return _load_map(path, _rel)


def load_preds(path):
    return _load_map(path, lambda r: r.get("pred", r.get("relation")))


def mcnemar(b, c):
    """Exact two-sided binomial McNemar on discordant counts b, c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = 2.0 * sum(math.comb(n, j) for j in range(k + 1)) / (2 ** n)
    return min(1.0, p)


def align(gold, branches):
    gold_ids = [i for i, g in gold.items() if g is not None]
    gold_set = set(gold_ids)
    # paired diagnostic denominator: intersection of gold ids covered by EVERY branch
    ids = [i for i in gold_ids if all(i in p for p in branches.values())]
    n = len(ids)
    metrics, metrics_full, coverage = {}, {}, {}
    warnings = []
    coverage_ok = True
    for name, pred in branches.items():
        pred_set = set(pred)
        missing = sorted(gold_set - pred_set)
        extra = sorted(pred_set - gold_set)
        if missing or extra:
            coverage_ok = False
            warnings.append(
                "branch %r: missing %d gold id(s), extra %d non-gold id(s) -> intersection n=%d is a "
                "PAIRED diagnostic only; use metrics_full (missing=wrong) as the system metric"
                % (name, len(missing), len(extra), n))
        coverage[name] = {"covered": len(gold_set & pred_set), "missing": len(missing),
                          "extra": len(extra), "missing_ids": missing[:50], "extra_ids": extra[:50]}
        # present-only (paired diagnostic) accuracy on the intersection
        correct = {i: (pred[i] == gold[i]) for i in ids}
        acc = sum(correct.values()) / n if n else None
        metrics[name] = {"acc": round(acc, 4) if acc is not None else None, "correct": correct}
        # full-denominator accuracy: a gold row with no prediction counts as WRONG
        full_correct = sum(1 for i in gold_ids if i in pred and pred[i] == gold[i])
        metrics_full[name] = round(full_correct / len(gold_ids), 4) if gold_ids else None
    pairs = []
    names = list(branches)
    for x in range(len(names)):
        for y in range(x + 1, len(names)):
            A, B = names[x], names[y]
            ca, cb = metrics[A]["correct"], metrics[B]["correct"]
            only_b = sum(1 for i in ids if cb[i] and not ca[i])   # B fixes, A wrong
            only_a = sum(1 for i in ids if ca[i] and not cb[i])   # A fixes, B wrong
            p = mcnemar(only_b, only_a)
            d = (metrics[B]["acc"] or 0) - (metrics[A]["acc"] or 0)
            if only_b > only_a and p < 0.05:
                verdict = "net_fix(%s>%s)" % (B, A)
            elif only_a > only_b and p < 0.05:
                verdict = "net_harm(%s<%s)" % (B, A)
            else:
                verdict = "inconclusive"
            pairs.append({"A": A, "B": B, "accA": metrics[A]["acc"], "accB": metrics[B]["acc"],
                          "delta_pp": round(d * 100, 2), "onlyB_correct": only_b,
                          "onlyA_correct": only_a, "p": round(p, 5), "verdict": verdict})
    return {"n": n, "n_gold": len(gold_ids), "coverage_ok": coverage_ok,
            "metrics": {k: v["acc"] for k, v in metrics.items()}, "metrics_full": metrics_full,
            "coverage": coverage, "warnings": warnings, "pairs": pairs}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Branch alignment + paired net-fix/harm verdict")
    ap.add_argument("--gold", required=True)
    ap.add_argument("--branch", action="append", required=True, help="NAME=preds.jsonl (repeatable)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--strict", action="store_true",
                    help="exit non-zero if branches do not all cover exactly the full gold id set")
    args = ap.parse_args(argv)
    branches = {}
    for spec in args.branch:
        name, _, path = spec.partition("=")
        branches[name] = load_preds(path)
    report = align(load_gold(args.gold), branches)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    for w in report["warnings"]:
        print("WARNING: " + w, file=sys.stderr)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    if args.strict and not report["coverage_ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
