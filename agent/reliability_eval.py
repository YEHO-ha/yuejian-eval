# -*- coding: utf-8 -*-
"""P14 reliability report with explicit answer-level / claim-level separation.

P13 called a normal classification run "claim_level".  P14 fixes that naming:
the classification metrics are reported as ``answer_level`` and ``claim_level``
is reserved for the real claim extraction + evidence comparison pipeline.  The
old ``evaluate_claim`` function remains as a compatibility alias for callers
that really meant answer-level classification, but it is not placed in
``claim_level`` by :func:`build_report`.
"""
from __future__ import annotations

import json
import os

from .contracts import AgentError


def _read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _answer_rows(run_dir):
    from .model_diagnostics import load_run, _overall
    run = load_run(run_dir)
    return run, _overall(run["rows"])


def evaluate_answer_level(run_dir):
    run, overall = _answer_rows(run_dir)
    source_record = run.get("source_run") or {}
    return {
        "status": "COMPLETED",
        "source": os.path.abspath(run_dir),
        "run_id": run.get("run_id"),
        "run_dir": os.path.abspath(run_dir),
        "app_version": source_record.get("app_version"),
        "model": run["model"],
        "dataset": run["dataset"],
        "dataset_sha256": run.get("dataset_sha256"),
        "dataset_alias": source_record.get("dataset_alias"),
        "prediction_alias": source_record.get("prediction_alias"),
        "label_order": source_record.get("label_order"),
        "label_order_source": source_record.get("label_order_source"),
        "label_mapping": source_record.get("label_mapping"),
        "metrics": overall,
        "n": len(run["rows"]),
        "samples": [{k: r.get(k) for k in ("id", "gold", "prediction", "confidence", "margin", "claim", "evidence")}
                    for r in run["rows"][:200]],
        "layer": "answer_level",
        "note": "classification metrics over answer/hallucination labels; NOT claim-level verification",
    }


def evaluate_claim(run_dir):
    """Deprecated compatibility alias: this is answer-level classification."""
    return evaluate_answer_level(run_dir)


def evaluate_span(gold_path, pred_path):
    from ._tooling import tool_module
    span_eval = tool_module("span_eval")
    char_span_prf, load_preds = span_eval.char_span_prf, span_eval.load_preds
    gold_rows = _read_jsonl(gold_path)
    pred_map = load_preds(pred_path)
    result = char_span_prf(gold_rows, pred_map)
    return {"status": "COMPLETED", "gold": os.path.abspath(gold_path),
            "pred": os.path.abspath(pred_path), "metrics": result, "layer": "character_level"}


def evaluate_span_run(run_dir):
    """Read a completed character-span run's real metrics from run.json."""
    path = os.path.join(run_dir, "run.json")
    if not os.path.isfile(path):
        return {"status": "NOT_PROVIDED", "reason": "run.json not found"}
    with open(path, encoding="utf-8-sig") as fh:
        run = json.load(fh)
    metrics = run.get("metrics") or {}
    if "char_f1" not in metrics and "f1" not in metrics:
        return {"status": "NOT_PROVIDED", "reason": "run has no character-span metrics"}
    return {"status": "COMPLETED", "source": os.path.abspath(run_dir),
            "model": (run.get("model") or {}).get("name") if isinstance(run.get("model"), dict) else run.get("model"),
            "metrics": metrics, "n": run.get("n_rows"), "layer": "character_level"}


def classify_errors(rows):
    from .research_diagnose import error_by_category
    return error_by_category(rows, gold_key="gold", pred_key="prediction")


def robustness(rows, scorer=None, thresholds=(0.1, 0.2, 0.3)):
    """Optional robustness screen using precomputed candidate/prob rows."""
    from ._tooling import tool_module
    screen = tool_module("robust_screen").screen
    cands = [r for r in rows if isinstance(r, dict) and r.get("candidates")]
    if not cands or scorer is None:
        return {"status": "NOT_PROVIDED",
                "reason": "provide candidate rows and a scorer to run robustness screening"}
    probs = []
    for row in cands:
        for cand in row.get("candidates") or []:
            score = scorer(cand)
            probs.append({"id": cand.get("id"), "prob": score})
    return {"status": "COMPLETED", "metrics": screen(cands, probs, thresholds=thresholds)}


def build_report(run_dir=None, span=None, error_rows=None, robustness_rows=None, span_run_dir=None,
                 claim_batch=None, claim_single=None):
    out = {"schema": "yuejian.reliability_report.v2", "status": "COMPLETED"}
    run_kind = None
    if run_dir and os.path.isfile(os.path.join(run_dir, "run.json")):
        with open(os.path.join(run_dir, "run.json"), encoding="utf-8-sig") as fh:
            run_kind = json.load(fh).get("kind")

    # Answer-level is the old classification layer, explicitly renamed.
    if run_dir and run_kind in (None, "classification"):
        out["answer_level"] = evaluate_answer_level(run_dir)
    else:
        out["answer_level"] = {"status": "NOT_PROVIDED"}

    # Claim-level comes only from the claim pipeline.
    if claim_batch is not None:
        out["claim_level"] = claim_batch
    elif claim_single is not None:
        out["claim_level"] = claim_single
    else:
        out["claim_level"] = {"status": "NOT_PROVIDED",
                              "reason": "provide answer/claim + evidence to run claim extraction and comparison"}

    if span:
        out["character_level"] = evaluate_span(span[0], span[1])
    elif span_run_dir:
        out["character_level"] = evaluate_span_run(span_run_dir)
    elif run_dir and run_kind == "character_span":
        out["character_level"] = evaluate_span_run(run_dir)
    else:
        out["character_level"] = {"status": "NOT_PROVIDED"}

    if not error_rows and run_dir and out.get("answer_level", {}).get("status") == "COMPLETED":
        from .model_diagnostics import load_run
        error_rows = load_run(run_dir)["rows"]
    if error_rows:
        out["error_taxonomy"] = classify_errors(error_rows)
    elif claim_batch is not None:
        from .claim_verify import error_taxonomy
        out["error_taxonomy"] = error_taxonomy(claim_batch.get("rows") or [])
    else:
        out["error_taxonomy"] = {"status": "NOT_PROVIDED"}
    if robustness_rows:
        out["robustness"] = robustness(robustness_rows)
    else:
        out["robustness"] = {"status": "NOT_PROVIDED"}
    answer = out.get("answer_level") or {}
    for key in ("run_id", "run_dir", "app_version", "model", "dataset", "dataset_sha256", "dataset_alias",
                "prediction_alias", "label_order", "label_order_source", "label_mapping"):
        if answer.get(key) is not None:
            out[key] = answer.get(key)
    out["limitations"] = ["answer_level and claim_level are separate; a missing layer is NOT_PROVIDED",
                          "claim-level heuristic output is experimental unless a real NLI model is configured",
                          "character-level metrics do not imply claim-level verdict accuracy"]
    return out
