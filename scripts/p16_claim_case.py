# -*- coding: utf-8 -*-
"""P16 claim-level recheck: real g25 checkpoint vs b4 rule baseline on locked devN03v2."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    import agent  # noqa: F401
except ImportError:
    sys.path.insert(0, ROOT)

from agent import claim_verify

BASE = os.path.join(ROOT, "docs", "P15_PRODUCT_1.0.0b3", "evidence", "real")
DATA = os.path.join(BASE, "devN03v2.jsonl")
PRED = os.path.join(BASE, "s17_n03v2_pos.jsonl")
OUT = os.path.join(ROOT, "docs", "P16_CORE_ACCEPTANCE_20270101", "evidence", "yuejian", "claim_level_case.json")
LABELS = ("supports", "refutes", "insufficient")


def read_jsonl(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def metric(pairs):
    n = len(pairs)
    valid = [(g, p) for g, p in pairs if g in LABELS and p in LABELS]
    correct = sum(1 for g, p in valid if g == p)
    per = {}
    for label in LABELS:
        tp = sum(1 for g, p in valid if g == label and p == label)
        fp = sum(1 for g, p in valid if g != label and p == label)
        fn = sum(1 for g, p in valid if g == label and p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per[label] = {"precision": round(precision, 6), "recall": round(recall, 6),
                      "f1": round(f1, 6), "support": sum(1 for g, _ in valid if g == label)}
    return {"n": n, "valid": len(valid), "coverage": round(len(valid) / n, 6) if n else 0.0,
            "accuracy": round(correct / len(valid), 6) if valid else None,
            "macro_f1": round(sum(x["f1"] for x in per.values()) / len(per), 6), "per_class": per}


def main():
    dataset = read_jsonl(DATA)
    preds = {str(x.get("id")): x for x in read_jsonl(PRED)}
    model_pairs = []
    rule_pairs = []
    details = []
    for row in dataset:
        rid = str(row.get("id"))
        gold = row.get("gold")
        p = preds.get(rid)
        if p:
            order = p.get("order") or ["supports", "refutes", "insufficient"]
            probs = p.get("probs") or []
            idx = max(range(len(probs)), key=lambda i: probs[i]) if probs else 0
            model_pred = order[idx]
        else:
            model_pred = None
        rule = claim_verify.run_single(claim=row.get("claim") or "", evidence=row.get("evidence") or "")
        rule_pred = rule.get("claims", [{}])[0].get("verdict") if rule.get("claims") else None
        model_pairs.append((gold, model_pred))
        rule_pairs.append((gold, rule_pred))
        details.append({"id": rid, "gold": gold, "model_prediction": model_pred,
                        "rule_prediction": rule_pred,
                        "model_actual_method": "REAL_NLI_MODEL_RAW_SCORE",
                        "rule_actual_method": "RULE_HEURISTIC"})
    report = {
        "schema": "yuejian.p16.claim_level_case.v1",
        "status": "COMPLETED",
        "dataset": {"path": DATA, "n_rows": len(dataset),
                    "description": "locked claim-level devN03v2; real project data"},
        "model": {"path": "/data/audio/yehaochuan/v84work/g25s4500_s17",
                  "label_order": ["supports", "refutes", "insufficient"],
                  "actual_method": "REAL_NLI_MODEL_RAW_SCORE",
                  "calibration_status": "RAW_MODEL_SCORE_UNCALIBRATED"},
        "rule_baseline": {"actual_method": "RULE_HEURISTIC", "metrics": metric(rule_pairs)},
        "real_model": {"actual_method": "REAL_NLI_MODEL_RAW_SCORE", "metrics": metric(model_pairs)},
        "details": details,
        "limitations": ["claim-level gold is from the locked project set; natural Cantonese human gold remains insufficient",
                        "raw model scores are not calibrated probabilities",
                        "rule baseline is not a trained NLI model and is reported separately"],
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2)[:5000])


if __name__ == "__main__":
    main()
