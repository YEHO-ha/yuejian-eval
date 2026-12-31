# -*- coding: utf-8 -*-
"""P16-04 independent correctness checks on held-out and boundary cases."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

try:
    import agent  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _jsonl(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _case(name, expected, actual, passed, detail=None):
    return {"name": name, "expected": expected, "actual": actual,
            "pass": bool(passed), "detail": detail or {}}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--p15-dir", default="docs/P15_PRODUCT_1.0.0b3")
    ap.add_argument("--external-dataset")
    ap.add_argument("--external-preds")
    ap.add_argument("--external-model")
    a = ap.parse_args(argv)

    from agent.eval_alignment import align_predictions, classification_metrics_v3
    from agent.claim_semantics import compare_semantics
    from agent.claim_verify import compare_claim
    from agent.yuejian_pipeline import run_pipeline
    from agent.reliability_eval import evaluate_span

    cases = []

    # 1. duplicate IDs must not be silently overwritten.
    ds = [{"id": "dup", "claim": "a", "evidence": "a", "gold": "supports"},
          {"id": "dup", "claim": "b", "evidence": "b", "gold": "refutes"}]
    pred = [{"id": "dup", "prediction": "supports"}, {"id": "dup", "prediction": "supports"}]
    al = align_predictions(ds, pred)
    cases.append(_case("duplicate_id_not_dict_overwrite",
                       "duplicate ids flagged and pairing not trustworthy",
                       {"alignment_status": al["alignment_status"],
                        "trustworthy_pairing": al["trustworthy_pairing"],
                        "duplicate_dataset_ids": al["dataset_duplicate_ids"]},
                       (not al["trustworthy_pairing"]) and bool(al["dataset_duplicate_ids"]),
                       {"ambiguous_rows": al["ambiguous_rows"]}))

    # 2. missing prediction rows: full denominator and coverage must be explicit.
    ds2 = [{"id": "m1", "claim": "a", "evidence": "a", "gold": "supports"},
           {"id": "m2", "claim": "b", "evidence": "b", "gold": "refutes"}]
    pred2 = [{"id": "m1", "prediction": "supports"}]
    al2 = align_predictions(ds2, pred2)
    met2 = classification_metrics_v3(al2, labels=["supports", "refutes", "insufficient"])
    cases.append(_case("missing_prediction_explicit",
                       "coverage < 1, missing count 1, full metrics present",
                       {"coverage": met2["coverage"], "missing": met2["missing_prediction_rows"],
                        "accuracy_full_as_wrong": met2["accuracy_full_as_wrong"],
                        "accuracy_valid": met2["accuracy_valid"]},
                       met2["coverage"] == 0.5 and met2["missing_prediction_rows"] == 1
                       and met2["accuracy_full_as_wrong"] is not None))

    # 3. shuffled prediction rows align by stable id, not file order.
    ds3 = [{"id": str(i), "claim": "c%d" % i, "evidence": "e", "gold": "supports"} for i in range(3)]
    pred3 = [{"id": "2", "prediction": "supports"}, {"id": "0", "prediction": "supports"},
             {"id": "1", "prediction": "supports"}]
    al3 = align_predictions(ds3, pred3)
    cases.append(_case("stable_id_alignment",
                       "3 matched even when prediction order is shuffled",
                       {"matched": al3["matched_rows"], "status": al3["alignment_status"],
                        "trustworthy": al3["trustworthy_pairing"]},
                       al3["matched_rows"] == 3 and al3["trustworthy_pairing"]))

    # 4. invalid gold/prediction labels are reported, not coerced.
    ds4 = [{"id": "inv", "claim": "a", "evidence": "a", "gold": "not-a-label"},
           {"id": "inv2", "claim": "b", "evidence": "b", "gold": "supports"}]
    pred4 = [{"id": "inv", "prediction": "supports"}, {"id": "inv2", "prediction": "nonsense"}]
    al4 = align_predictions(ds4, pred4)
    met4 = classification_metrics_v3(al4, labels=["supports", "refutes", "insufficient"])
    cases.append(_case("invalid_labels_reported",
                       "invalid gold/pred counts > 0 and valid metrics exclude them",
                       {"invalid_gold": met4["invalid_gold"], "invalid_pred": met4["invalid_pred"],
                        "valid_scored_rows": met4["valid_scored_rows"]},
                       met4["invalid_gold"] >= 1 and met4["invalid_pred"] >= 1))

    # 5. missing numeric evidence must remain insufficient, not refutes.
    sem5 = compare_semantics("某公司2023年营业收入同比增长6.8%。",
                             "公司发布年度报告，营业收入保持增长，未披露具体增速。")
    cases.append(_case("missing_number_is_insufficient",
                       "insufficient with NUMBER_NOT_IN_EVIDENCE",
                       {"relation": sem5["relation"], "reason_codes": sem5["reason_codes"]},
                       sem5["relation"] == "insufficient"
                       and "NUMBER_NOT_IN_EVIDENCE" in sem5["reason_codes"]))

    # 6. high lexical overlap with a different leading entity must not be support.
    sem6 = compare_semantics("A公司2023年营业收入同比增长6.8%。",
                             "B公司2023年营业收入同比增长6.8%。")
    cv6 = compare_claim("A公司2023年营业收入同比增长6.8%。", "B公司2023年营业收入同比增长6.8%。")
    cases.append(_case("high_overlap_entity_mismatch_not_support",
                       "insufficient / not supports; heuristic explicitly uncalibrated",
                       {"semantic_relation": sem6["relation"], "verdict": cv6.get("verdict"),
                        "score_type": cv6.get("score_type"), "confidence": cv6.get("confidence")},
                       sem6["relation"] == "insufficient" and cv6.get("verdict") != "supports"
                       and cv6.get("confidence") is None))

    # 7. heuristic scores are not described as calibrated probabilities.
    cases.append(_case("heuristic_not_probability",
                       "actual_method=RULE_HEURISTIC, score_type=HEURISTIC_UNCALIBRATED, confidence None",
                       {"actual_method": cv6.get("actual_method"), "score_type": cv6.get("score_type"),
                        "confidence": cv6.get("confidence")},
                       cv6.get("actual_method") == "RULE_HEURISTIC"
                       and cv6.get("score_type") == "HEURISTIC_UNCALIBRATED"
                       and cv6.get("confidence") is None))

    # 8. model load failure must be an explicit rule fallback, not real inference.
    fallback = run_pipeline("某公司营业收入增长6.8%。", "公司没有披露具体数据。",
                            use_model=True, model_dir=os.path.join(tempfile.gettempdir(), "p16_no_such_model"),
                            label_order=["supports", "refutes", "insufficient"])
    cases.append(_case("model_failure_is_explicit_fallback",
                       "RULE_HEURISTIC_FALLBACK / FAILED / reason present",
                       {"actual_method": fallback.get("actual_method"),
                        "model_status": fallback.get("model_status"),
                        "fallback_reason": fallback.get("fallback_reason")},
                       fallback.get("actual_method") == "RULE_HEURISTIC_FALLBACK"
                       and fallback.get("model_status") == "FAILED"
                       and bool(fallback.get("fallback_reason"))))

    # 9. invalid character coordinates are rejected, not silently clipped.
    with tempfile.TemporaryDirectory() as td:
        gold = os.path.join(td, "gold.jsonl")
        pred = os.path.join(td, "pred.jsonl")
        with open(gold, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": "s1", "answer": "short", "gold_spans": [[0, 3]]}) + "\n")
        with open(pred, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": "s1", "status": "completed",
                                 "spans": [{"start": 0, "end": 99}]}) + "\n")
        span_result = evaluate_span(gold, pred)
    spm = span_result.get("metrics") or {}
    cases.append(_case("invalid_span_coordinates",
                       "invalid span counted as failed, not scored",
                       {"failed": spm.get("failed"), "char_fp": spm.get("char_fp"),
                        "f1": spm.get("f1")},
                       spm.get("failed") == 1 and spm.get("char_fp") == 0))

    # 10. quick vs deep scan must not be described as equivalent.
    qpath = os.path.join(a.p15_dir, "data_governance_40k_quick.json")
    dpath = os.path.join(a.p15_dir, "data_governance_40k_deep.json")
    q = json.load(open(qpath, encoding="utf-8"))
    d = json.load(open(dpath, encoding="utf-8"))
    qc = q["audit"]["near_duplicate_meta"]["coverage"]
    dc = d["audit"]["near_duplicate_meta"]["coverage"]
    cases.append(_case("quick_scan_not_full_scan",
                       "quick coverage < deep coverage and quick is marked partial",
                       {"quick_coverage": qc, "deep_coverage": dc,
                        "quick_uncovered_reason": q["audit"]["near_duplicate_meta"].get("uncovered_reason")},
                       qc < dc and qc < 1.0 and q["audit"]["near_duplicate_meta"].get("uncovered_reason") == "max_rows"))

    # 11. External holdout metrics, when supplied, must align every row.
    if a.external_dataset and a.external_preds:
        ext_ds = _jsonl(a.external_dataset)
        ext_pred = _jsonl(a.external_preds)
        ea = align_predictions(ext_ds, ext_pred)
        em = classification_metrics_v3(ea, labels=["faithful", "hallucinated"])
        cases.append(_case("external_holdout_alignment",
                           "all external rows matched; no silent missing rows",
                           {"rows": em["total"], "matched": ea["matched_rows"],
                            "missing": em["missing_prediction_rows"], "coverage": em["coverage"],
                            "accuracy": em["accuracy"]},
                           em["missing_prediction_rows"] == 0 and em["coverage"] == 1.0))

    out = {
        "schema": "yuejian.p16.holdout_check.v1",
        "status": "PASS" if all(c["pass"] for c in cases) else "FAIL",
        "cases_total": len(cases),
        "cases_passed": sum(1 for c in cases if c["pass"]),
        "cases": cases,
        "external": {"dataset": a.external_dataset, "predictions": a.external_preds,
                     "model": a.external_model},
        "boundary": "Synthetic edge cases are marked only for control-flow checks; they are not real-data performance claims.",
    }
    _write_json(a.out, out)
    print(json.dumps({"status": out["status"], "passed": out["cases_passed"], "total": len(cases),
                      "out": a.out}, ensure_ascii=False))
    return 0 if out["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
