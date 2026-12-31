# -*- coding: utf-8 -*-
"""Build the P15 real-model acceptance report from real inference outputs."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agent.eval_alignment import align_predictions, classification_metrics_v3
from agent._tooling import tool_module


BASE = os.path.join(ROOT, "docs", "P15_PRODUCT_1.0.0b3", "evidence", "real")
DATA = os.path.join(BASE, "nat_tristate_dev2.jsonl")
OUT = os.path.join(ROOT, "docs", "P15_PRODUCT_1.0.0b3", "real_acceptance.json")


def read_jsonl(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def normalize_prediction(path, out_path):
    rows = []
    for row in read_jsonl(path):
        order = row.get("order") or ["supports", "refutes", "insufficient"]
        probs = row.get("probs") or []
        idx = max(range(len(probs)), key=lambda i: probs[i]) if probs else 0
        item = {"id": row.get("id"), "gold": row.get("gold"),
                "prediction": order[idx], "probs": probs, "order": order,
                "confidence": probs[idx] if probs else None}
        rows.append(item)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return rows


def run_model(name, pred_path):
    rows = normalize_prediction(pred_path, os.path.join(BASE, name + "_normalized.jsonl"))
    dataset = read_jsonl(DATA)
    alignment = align_predictions(dataset, rows)
    metrics = classification_metrics_v3(alignment)
    return {"name": name, "prediction_file": pred_path, "normalized_file": os.path.join(BASE, name + "_normalized.jsonl"),
            "alignment": {k: alignment[k] for k in ("dataset_total_rows", "dataset_unique_ids",
                                                     "prediction_total_rows", "matched_rows",
                                                     "missing_prediction_rows", "alignment_status",
                                                     "trustworthy_pairing")},
            "metrics": metrics, "rows": alignment["rows"]}


def paired(run_a, run_b):
    a = {r["_row_key"]: r for r in run_a["rows"] if r.get("prediction_row")}
    b = {r["_row_key"]: r for r in run_b["rows"] if r.get("prediction_row")}
    keys = sorted(set(a) & set(b))
    ca = [str(a[k].get("gold")) == str(a[k]["prediction_row"].get("prediction")) for k in keys]
    cb = [str(b[k].get("gold")) == str(b[k]["prediction_row"].get("prediction")) for k in keys]
    test = tool_module("paired_test").mcnemar(ca, cb)
    return {"model_a": run_a["name"], "model_b": run_b["name"], "n": len(keys),
            "acc_a": round(sum(ca) / len(ca), 6) if ca else None,
            "acc_b": round(sum(cb) / len(cb), 6) if cb else None,
            "delta_pp": round((sum(cb) / len(cb) - sum(ca) / len(ca)) * 100, 2) if ca else None,
            "only_a_correct": sum(1 for x, y in zip(ca, cb) if x and not y),
            "only_b_correct": sum(1 for x, y in zip(ca, cb) if y and not x),
            "mcnemar": test}


def main():
    a = run_model("g25s4500_s17", os.path.join(BASE, "s17_dev2_pos.jsonl"))
    b = run_model("g25s4500_s29", os.path.join(BASE, "s29_dev2_pos.jsonl"))
    report = {
        "schema": "yuejian.p15.real_acceptance.v1",
        "status": "COMPLETED",
        "dataset": {"path": DATA, "n_rows": len(read_jsonl(DATA)),
                    "description": "locked tri-state dev2; real project data, not synthetic"},
        "model_diagnostics": [a["metrics"], b["metrics"]],
        "paired": paired(a, b),
        "limitations": [
            "g25s4500_s17 and g25s4500_s29 are seed checkpoints of the same training recipe; this is a seed comparison, not a general model capability claim.",
            "Metrics use the full dataset denominator; missing/invalid predictions are counted as wrong for accuracy_full_as_wrong.",
            "No new training was performed; inputs are existing authorized project checkpoints."
        ],
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
