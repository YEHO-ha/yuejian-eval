# -*- coding: utf-8 -*-
"""P16-02 real YueJian case: recompute metrics and run a small real-model smoke.

This script is intentionally an acceptance driver, not a product feature.  It
reads the locked P15 evidence files, recomputes model metrics from raw rows, and
can be pointed at real model directories on the authorized server for a small
live smoke.  It never trains or invents model outputs.
"""
from __future__ import annotations

import argparse
import json
import os
import time


def _read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _alignment_metrics(dataset_rows, prediction_rows, labels):
    from agent.eval_alignment import align_predictions, classification_metrics_v3
    alignment = align_predictions(dataset_rows, prediction_rows)
    metrics = classification_metrics_v3(alignment, labels=labels)
    return alignment, metrics


def _to_model_rows(dataset_rows, prediction_rows):
    gold = {str(r.get("id")): r.get("gold") for r in dataset_rows}
    return [{"id": str(r.get("id")), "gold": gold.get(str(r.get("id"))),
             "prediction": r.get("prediction")} for r in prediction_rows]


def _common_errors(dataset_rows, prediction_rows):
    gold = {str(r.get("id")): r.get("gold") for r in dataset_rows}
    counts = {}
    examples = {}
    for row in prediction_rows:
        key = str(row.get("id"))
        g, p = gold.get(key), row.get("prediction")
        if g is None or p is None or str(g) == str(p):
            continue
        pair = "%s->%s" % (g, p)
        counts[pair] = counts.get(pair, 0) + 1
        examples.setdefault(pair, []).append(key)
    return {"counts": counts, "examples": {k: v[:8] for k, v in examples.items()}}


def run(args):
    result = {"schema": "yuejian.p16.yuejian_case.v1", "status": "COMPLETED",
              "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
              "inputs": {}}
    dataset = _read_jsonl(args.dev2)
    s17 = _read_jsonl(args.pred_s17)
    s29 = _read_jsonl(args.pred_s29)
    labels = ["supports", "refutes", "insufficient"]
    result["inputs"] = {"dev2_rows": len(dataset), "s17_rows": len(s17), "s29_rows": len(s29)}

    for name, preds in (("s17", s17), ("s29", s29)):
        alignment, metrics = _alignment_metrics(dataset, preds, labels)
        result[name] = {
            "metrics": metrics,
            "alignment": {k: alignment.get(k) for k in (
                "dataset_total_rows", "prediction_total_rows", "matched_rows",
                "missing_prediction_rows", "ambiguous_rows", "alignment_status",
                "trustworthy_pairing", "dataset_duplicate_ids", "prediction_duplicate_ids")},
        }

    from agent.research_diagnose import compare_models, paired_net_repair
    model_rows = {"g25s4500_s17": _to_model_rows(dataset, s17),
                  "g25s4500_s29": _to_model_rows(dataset, s29)}
    result["paired"] = paired_net_repair(model_rows)
    result["common_errors_s17"] = _common_errors(dataset, s17)
    result["common_errors_s29"] = _common_errors(dataset, s29)
    result["comparison_boundary"] = (
        "g25s4500_s17 and g25s4500_s29 are seed checkpoints of the same training "
        "recipe; this is a stability comparison, not a model-architecture superiority claim."
    )

    if args.claim and args.model_dir:
        from agent.yuejian_pipeline import run_pipeline
        claim_rows = _read_jsonl(args.claim)
        live = []
        for row in claim_rows[:args.live_rows]:
            try:
                report = run_pipeline(row.get("claim") or "", row.get("evidence") or "",
                                      use_model=True, model_dir=args.model_dir,
                                      label_order=labels)
                live.append({"id": row.get("id"), "gold": row.get("gold"),
                             "verdict": report.get("verdict"),
                             "actual_method": report.get("actual_method"),
                             "model_status": report.get("model_status"),
                             "fallback_reason": report.get("fallback_reason"),
                             "scores": (report.get("stages", {}).get("relation_verifier", {}).get("model") or {}).get("scores")})
            except Exception as exc:
                live.append({"id": row.get("id"), "gold": row.get("gold"),
                             "verdict": None, "actual_method": "ERROR",
                             "model_status": "FAILED", "fallback_reason": str(exc), "scores": None})
        result["claim_live_smoke"] = {
            "n": len(live), "model_dir": args.model_dir, "label_order": labels,
            "rows": live,
            "correct": sum(1 for x in live if x.get("verdict") == x.get("gold")),
            "accuracy": (sum(1 for x in live if x.get("verdict") == x.get("gold")) / len(live)) if live else None,
            "all_real": all(x.get("actual_method") == "REAL_NLI_MODEL" for x in live),
        }

    if args.relation_pool:
        from agent.data_diagnostics import diagnose_dataset
        result["data_governance"] = diagnose_dataset(
            args.relation_pool, dataset_id=args.dataset_id,
            text_field=args.text_field, claim_field=args.claim_field,
            evidence_field=args.evidence_field, label_field=args.label_field,
            scan_mode=args.scan_mode, max_rows=args.max_rows or None)
    result["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _write_json(args.out, result)
    print(json.dumps({"status": result["status"], "out": args.out,
                      "dev2_rows": len(dataset), "live_rows": len(result.get("claim_live_smoke", {}).get("rows", []))},
                     ensure_ascii=False))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev2", required=True)
    ap.add_argument("--pred-s17", required=True)
    ap.add_argument("--pred-s29", required=True)
    ap.add_argument("--claim")
    ap.add_argument("--model-dir")
    ap.add_argument("--live-rows", type=int, default=20)
    ap.add_argument("--relation-pool")
    ap.add_argument("--dataset-id", default="cfever_relation_pool_ts")
    ap.add_argument("--text-field", default="evidence")
    ap.add_argument("--claim-field", default="claim")
    ap.add_argument("--evidence-field", default="evidence")
    ap.add_argument("--label-field", default="label")
    ap.add_argument("--scan-mode", default="quick")
    ap.add_argument("--max-rows", type=int, default=0)
    ap.add_argument("--out", required=True)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
