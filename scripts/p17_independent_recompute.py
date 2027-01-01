# -*- coding: utf-8 -*-
"""Independent P17 metric/label-order audit.

This intentionally does not import the project's metric code. It reads the same
real dataset/prediction files and independently recomputes accuracy and macro-F1
so the report can be checked against the Studio JSON.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def derive_prediction(row):
    pred = row.get("prediction") or row.get("pred")
    if pred is not None:
        return str(pred)
    probs = row.get("probs") or row.get("probabilities")
    order = row.get("order") or row.get("labels") or []
    if isinstance(probs, dict) and probs:
        return str(max(probs.items(), key=lambda kv: float(kv[1] or 0.0))[0])
    if isinstance(probs, (list, tuple)) and probs:
        idx = max(range(len(probs)), key=lambda i: float(probs[i] or 0.0))
        return str(order[idx]) if idx < len(order) else str(idx)
    return None


def score(dataset_rows, pred_rows):
    gold = {str(r.get("id")): str(r.get("gold", r.get("label"))) for r in dataset_rows}
    seen = {}
    orders = set()
    for row in pred_rows:
        rid = str(row.get("id"))
        order = row.get("order") or row.get("labels")
        if isinstance(order, (list, tuple)):
            orders.add(tuple(str(x) for x in order))
        if rid in gold and rid not in seen:
            seen[rid] = derive_prediction(row)
    pairs = [(gold[i], seen[i]) for i in sorted(gold) if seen.get(i) is not None]
    total = len(pairs)
    correct = sum(1 for g, p in pairs if g == p)
    labels = sorted({g for g, _ in pairs})
    per = {}
    for label in labels:
        tp = sum(1 for g, p in pairs if g == label and p == label)
        fp = sum(1 for g, p in pairs if g != label and p == label)
        fn = sum(1 for g, p in pairs if g == label and p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per[label] = {"precision": round(precision, 6), "recall": round(recall, 6),
                      "f1": round(f1, 6), "support": sum(1 for g, _ in pairs if g == label)}
    macro = sum(v["f1"] for v in per.values()) / len(per) if per else 0.0
    return {
        "total": total,
        "correct": correct,
        "accuracy": round(correct / total, 6) if total else None,
        "macro_f1": round(macro, 6) if total else None,
        "label_order_values": [list(x) for x in sorted(orders)],
        "label_order_consistent": len(orders) == 1,
        "label_order": list(next(iter(orders))) if len(orders) == 1 else None,
        "per_class": per,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--pred-a", required=True)
    ap.add_argument("--pred-b", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    ds = read_jsonl(args.dataset)
    a = score(ds, read_jsonl(args.pred_a))
    b = score(ds, read_jsonl(args.pred_b))
    expected = {"a": {"accuracy": 0.844286, "macro_f1": 0.817211},
                "b": {"accuracy": 0.842143, "macro_f1": 0.815505}}
    checks = {}
    for key, result in (("a", a), ("b", b)):
        checks[key] = {
            "accuracy_matches": abs((result["accuracy"] or 0) - expected[key]["accuracy"]) <= 1e-6,
            "macro_f1_matches": abs((result["macro_f1"] or 0) - expected[key]["macro_f1"]) <= 1e-6,
        }
    out = {
        "schema": "yuejian.p17.independent_recompute.v1",
        "method": "independent Python implementation; not agent.eval_alignment",
        "dataset": os.path.abspath(args.dataset),
        "dataset_rows": len(ds),
        "dataset_sha256": sha256(args.dataset),
        "pred_a": os.path.abspath(args.pred_a),
        "pred_a_sha256": sha256(args.pred_a),
        "pred_b": os.path.abspath(args.pred_b),
        "pred_b_sha256": sha256(args.pred_b),
        "s17": a,
        "s29": b,
        "expected": expected,
        "checks": checks,
        "all_checks_pass": all(v["accuracy_matches"] and v["macro_f1_matches"] for v in checks.values()),
        "canonical_label_order": ["supports", "refutes", "insufficient"],
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["all_checks_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
