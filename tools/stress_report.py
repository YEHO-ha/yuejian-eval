"""Balanced stress reporting for the evidence-stress test (Issue#6 P2).

Problem: the legacy `evaluate_stress` reports a single `stress_acc`, but auto stress pairs are
imbalanced (remove/distractor both expect `insufficient`, which models detect ~always) -> the
single accuracy over-estimates robustness.

This tool takes a stress-pair prediction dump (JSONL: id, expected, predicted, kind, lang) and
reports per-label P/R/F1 + macro-F1 + Wilson CI + confusion + an explicit imbalance flag, so a
skewed stress set cannot masquerade as high robustness.

Torch-free; stdlib only.
"""
import argparse
import json
import math
import sys

LABELS = ("supports", "refutes", "insufficient")


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def prf(tp, fp, fn):
    P = tp / (tp + fp) if tp + fp else 0.0
    R = tp / (tp + fn) if tp + fn else 0.0
    F = 2 * P * R / (P + R) if P + R else 0.0
    return round(P, 4), round(R, 4), round(F, 4)


def stress_report(rows, imbalance_ratio=1.5):
    labels = [r.get("expected", r.get("gold")) for r in rows]
    pred = [r.get("predicted", r.get("pred")) for r in rows]
    n = len(rows)
    counts = {l: labels.count(l) for l in LABELS}
    present = [l for l in LABELS if counts[l] > 0]
    per = {}
    for l in LABELS:
        tp = sum(1 for a, b in zip(labels, pred) if a == l and b == l)
        fp = sum(1 for a, b in zip(labels, pred) if a != l and b == l)
        fn = sum(1 for a, b in zip(labels, pred) if a == l and b != l)
        P, R, F = prf(tp, fp, fn)
        per[l] = {"n": counts[l], "P": P, "R": R, "F1": F}
    macro = round(sum(per[l]["F1"] for l in present) / len(present), 4) if present else 0.0
    correct = sum(1 for a, b in zip(labels, pred) if a == b)
    acc = round(correct / n, 4) if n else 0.0
    cmax = max(counts.values()) if counts else 0
    cmin = min((v for v in counts.values() if v > 0), default=0)
    ratio = round(cmax / cmin, 2) if cmin else None
    imbalanced = (ratio is None) or (ratio > imbalance_ratio) or (len(present) < 2)
    by_kind = {}
    for k in sorted({r.get("kind", "?") for r in rows}):
        sub = [(a, b) for a, b, r in zip(labels, pred, rows) if r.get("kind", "?") == k]
        by_kind[k] = {"n": len(sub), "acc": round(sum(1 for a, b in sub if a == b) / len(sub), 4) if sub else 0.0}
    # confusion matrix (rows=expected, cols=predicted) over labels actually present; expose the dominant
    # off-diagonal (which class is confused with which), since a bare per-label F1 hides the error direction.
    present_all = [l for l in LABELS if counts[l] > 0 or l in pred]
    row_labels = present if present else list(LABELS)
    confusion = {a: {b: 0 for b in present_all} for a in row_labels}
    err_pairs = {}
    for a, b in zip(labels, pred):
        if a in confusion and b in confusion[a]:
            confusion[a][b] += 1
        if a != b:
            key = "%s->%s" % (a, b)
            err_pairs[key] = err_pairs.get(key, 0) + 1
    n_errors = sum(err_pairs.values())
    top_error = max(err_pairs.items(), key=lambda kv: kv[1]) if err_pairs else None
    return {
        "n": n, "accuracy": acc, "accuracy_wilson95": wilson(correct, n),
        "macro_F1": macro, "per_label": per, "label_counts": counts,
        "confusion": confusion, "errors": n_errors, "error_pairs": err_pairs,
        "top_error": {"pair": top_error[0], "n": top_error[1]} if top_error else None,
        "imbalance_ratio": ratio, "imbalanced": imbalanced,
        "by_kind": by_kind,
        "note": "Report macro-F1 + per-label + Wilson CI; a single accuracy on an imbalanced set over-estimates robustness. See confusion/error_pairs for error direction.",
    }


def load(p):
    with open(p, encoding="utf-8-sig") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Balanced stress report (per-label + macro-F1 + Wilson CI).")
    ap.add_argument("pairs", help="JSONL with id/expected/predicted[/kind/lang]")
    ap.add_argument("--out", help="write JSON report here")
    ap.add_argument("--min-macro", type=float, default=None,
                    help="exit 2 if macro_F1 < this (CI gate)")
    a = ap.parse_args(argv)
    rep = stress_report(load(a.pairs))
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if rep["imbalanced"]:
        print(f"WARNING: stress set imbalanced (ratio={rep['imbalance_ratio']}); single accuracy over-estimates.", file=sys.stderr)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    if a.min_macro is not None and rep["macro_F1"] < a.min_macro:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
