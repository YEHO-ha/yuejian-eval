# -*- coding: utf-8 -*-
"""P14 claim-level reliability: extract, qualify, compare, three-state judge.

The module never calls an answer-level classifier and calls it claim
verification.  A local NLI model is optional; without one it returns an openly
labelled experimental heuristic.  Missing layers are reported, never invented.
"""
from __future__ import annotations

import math
import re

from .claim_extract import extract_claims, extract_answer
from .qualifier import analyze as analyze_qualifiers
from .claim_semantics import compare_semantics
from .contracts import AgentError

LABELS = ("supports", "refutes", "insufficient")


def _tokens(text):
    return [x.lower() for x in re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]", str(text or ""))]


def _overlap(claim, evidence):
    c = _tokens(claim)
    e = set(_tokens(evidence))
    if not c:
        return 0.0
    return sum(1 for x in c if x in e) / float(len(c))


def _numbers(text):
    try:
        from ._tooling import tool_module
        numerals = tool_module("slot_num").numerals
        return [(int(a), int(b), float(v), s) for (a, b, v, s) in numerals(str(text or ""))]
    except Exception:
        return []


def _normalize_evidence(evidence):
    if evidence is None:
        return []
    if isinstance(evidence, str):
        return [{"id": "e0", "text": evidence}] if evidence.strip() else []
    if isinstance(evidence, dict):
        text = evidence.get("text") or evidence.get("content") or evidence.get("passage") or ""
        return [{"id": str(evidence.get("id") or "e0"), "text": str(text)}] if str(text).strip() else []
    out = []
    for i, item in enumerate(evidence):
        if isinstance(item, dict):
            text = item.get("text") or item.get("content") or item.get("passage") or ""
            if str(text).strip():
                out.append({"id": str(item.get("id") or ("e%d" % i)), "text": str(text),
                            "meta": {k: v for k, v in item.items() if k not in ("text",)}})
        elif str(item).strip():
            out.append({"id": "e%d" % i, "text": str(item)})
    return out


def _select(claim, evidences, topk=2):
    if not evidences:
        return []
    try:
        from ._tooling import tool_module
        selected = tool_module("evidence_stress").select(claim, evidences, topk=topk)
        return selected or evidences[:topk]
    except Exception:
        return evidences[:topk]


def _label_to_state(label):
    low = str(label or "").lower()
    if any(x in low for x in ("entail", "support", "true")):
        return "supports"
    if any(x in low for x in ("contradict", "refut", "false")):
        return "refutes"
    if any(x in low for x in ("neutral", "insufficient", "unknown")):
        return "insufficient"
    if low in LABELS:
        return low
    return None


def _nli(claim, evidence, model_dir):
    try:
        from .model_adapters import HFClassificationAdapter
        adapter = HFClassificationAdapter()
        info = adapter.inspect(model_dir)
        labels = [str(x) for x in (info.get("labels") or [])]
        if not labels:
            return {"status": "NOT_PROVIDED", "reason": "model labels missing"}
        result = adapter.predict([{"id": "c", "claim": claim, "evidence": evidence}], model_dir,
                                 batch_size=8, max_length=384, device="cpu")
        row = (result.get("rows") or [{}])[0]
        scores = row.get("scores") or []
        if len(scores) != len(labels):
            return {"status": "NOT_PROVIDED", "reason": "model output shape mismatch"}
        idx = max(range(len(scores)), key=lambda i: scores[i])
        state = _label_to_state(labels[idx])
        if state is None:
            return {"status": "NOT_PROVIDED", "reason": "labels are not NLI-compatible: %s" % labels}
        return {"status": "COMPLETED", "verdict": state, "confidence": float(scores[idx]),
                "scores": {labels[i]: float(scores[i]) for i in range(len(labels))},
                "method": "REAL_MODEL", "experimental": False}
    except Exception as exc:
        return {"status": "NOT_PROVIDED", "reason": "local model unavailable: %s" % exc,
                "method": "BLOCKED_NO_LOCAL_NLI_MODEL"}


def _heuristic(claim, evidence_text):
    """P15 semantic shortlist.  No calibrated confidence is exposed."""
    semantic = compare_semantics(claim, evidence_text)
    verdict = semantic["relation"]
    components = {
        "evidence_coverage": round(_overlap(claim, evidence_text), 6),
        "semantic_supports": len(semantic.get("supports") or []),
        "semantic_conflicts": len(semantic.get("conflicts") or []),
        "scope_mismatch": len(semantic.get("scope_mismatch") or []),
        "matched_numbers": len(semantic.get("matched_numbers") or []),
    }
    return {
        "status": "COMPLETED",
        "verdict": verdict,
        "confidence": None,
        "scores": {"supports": 0.0, "refutes": 0.0, "insufficient": 1.0}
        if verdict == "insufficient" else {"supports": 0.0, "refutes": 0.0, "insufficient": 0.0},
        "score_type": "HEURISTIC_UNCALIBRATED",
        "heuristic_components": components,
        "method": "EXPERIMENTAL_HEURISTIC",
        "actual_method": "RULE_HEURISTIC",
        "experimental": True,
        "reason": ",".join(semantic.get("reason_codes") or []),
        "semantic": semantic,
        "conflicts": semantic.get("conflicts") or [],
        "scope_mismatch": semantic.get("scope_mismatch") or [],
        "doubt_spans": semantic.get("doubt_spans") or [],
        "missing_numbers": semantic.get("missing_numbers") or [],
        "review_status": semantic.get("review_status"),
    }


def _doubt_spans(claim, evidence_text, verdict, qualifiers):
    spans = []
    claim_nums = _numbers(claim)
    e_vals = {round(v, 6) for _, _, v, _ in _numbers(evidence_text)}
    for (a, b, v, s) in claim_nums:
        if round(v, 6) not in e_vals:
            spans.append({"start": a, "end": b, "text": claim[a:b], "reason": "number_not_in_evidence",
                          "kind": "quantity"})
    for item in (qualifiers.get("items") or []):
        if item.get("type") in ("quantity", "time", "negation") and item["text"] not in evidence_text:
            spans.append({"start": item["start"], "end": item["end"], "text": item["text"],
                          "reason": "%s_not_in_evidence" % item["type"], "kind": item["type"]})
    if not spans and verdict == "refutes":
        spans.append({"start": 0, "end": len(claim), "text": claim,
                      "reason": "claim_contradicted_by_evidence", "kind": "whole_claim"})
    # merge overlapping spans
    spans.sort(key=lambda x: (x["start"], x["end"]))
    merged = []
    for span in spans:
        if merged and span["start"] <= merged[-1]["end"]:
            merged[-1]["end"] = max(merged[-1]["end"], span["end"])
            merged[-1]["text"] = claim[merged[-1]["start"]:merged[-1]["end"]]
            merged[-1]["reason"] = merged[-1]["reason"] + ";" + span["reason"]
        else:
            merged.append(span)
    return merged


def compare_claim(claim, evidence, model_dir=None):
    evidences = _select(claim, _normalize_evidence(evidence), topk=2)
    evidence_text = "\n".join(x.get("text", "") for x in evidences)
    qualifiers = analyze_qualifiers(claim)
    model_status = "NOT_PROVIDED"
    if not str(evidence_text).strip():
        semantic = compare_semantics(claim, "")
        judged = {
            "status": "COMPLETED", "verdict": "insufficient", "confidence": None,
            "scores": None, "score_type": "HEURISTIC_UNCALIBRATED",
            "method": "EXPERIMENTAL_HEURISTIC", "actual_method": "RULE_HEURISTIC",
            "experimental": True, "reason": "no_evidence",
            "semantic": semantic, "conflicts": [], "scope_mismatch": [], "doubt_spans": [],
            "review_status": "pending_verification",
        }
    elif model_dir:
        model_status = "AVAILABLE"
        judged = _nli(claim, evidence_text, model_dir)
        if judged.get("status") != "COMPLETED":
            semantic = compare_semantics(claim, evidence_text)
            judged = {
                "status": "COMPLETED", "verdict": semantic["relation"], "confidence": None,
                "scores": None, "score_type": "HEURISTIC_UNCALIBRATED",
                "method": "EXPERIMENTAL_HEURISTIC", "actual_method": "RULE_HEURISTIC_FALLBACK",
                "experimental": True, "reason": judged.get("reason") or "model_unavailable",
                "model_status": "FAILED", "model_path": model_dir,
                "semantic": semantic, "conflicts": semantic.get("conflicts") or [],
                "scope_mismatch": semantic.get("scope_mismatch") or [],
                "doubt_spans": semantic.get("doubt_spans") or [],
                "review_status": "pending_verification" if semantic["relation"] == "insufficient" else "auto_checked",
            }
        else:
            model_status = "REAL_MODEL"
            judged["actual_method"] = "REAL_NLI_MODEL"
            judged["score_type"] = "RAW_MODEL_SCORE_UNCALIBRATED"
            judged["calibration_status"] = "RAW_MODEL_SCORE"
            judged["semantic"] = compare_semantics(claim, evidence_text)
    else:
        semantic = compare_semantics(claim, evidence_text)
        judged = {
            "status": "COMPLETED", "verdict": semantic["relation"], "confidence": None,
            "scores": None, "score_type": "HEURISTIC_UNCALIBRATED",
            "method": "EXPERIMENTAL_HEURISTIC", "actual_method": "RULE_HEURISTIC",
            "experimental": True, "reason": ",".join(semantic.get("reason_codes") or []),
            "semantic": semantic, "conflicts": semantic.get("conflicts") or [],
            "scope_mismatch": semantic.get("scope_mismatch") or [],
            "doubt_spans": semantic.get("doubt_spans") or [],
            "review_status": semantic.get("review_status"),
        }
    spans = judged.get("doubt_spans")
    if spans is None:
        spans = _doubt_spans(claim, evidence_text, judged.get("verdict"), qualifiers)
    return {
        "schema": "yuejian.claim_verification.v2",
        "claim": claim,
        "evidence_used": evidences,
        "qualifiers": qualifiers,
        "verdict": judged.get("verdict"),
        "confidence": judged.get("confidence"),
        "scores": judged.get("scores"),
        "score_type": judged.get("score_type", "HEURISTIC_UNCALIBRATED"),
        "heuristic_components": judged.get("heuristic_components"),
        "method": judged.get("method"),
        "actual_method": judged.get("actual_method", "RULE_HEURISTIC"),
        "model_status": judged.get("model_status", model_status),
        "calibration_status": judged.get("calibration_status"),
        "experimental": bool(judged.get("experimental")),
        "reason": judged.get("reason"),
        "review_status": judged.get("review_status", "pending_verification"),
        "judgement_basis": {
            "supports": (judged.get("semantic") or {}).get("supports") or [],
            "conflicts": judged.get("conflicts") or [],
            "scope_mismatch": judged.get("scope_mismatch") or [],
            "reason_codes": (judged.get("semantic") or {}).get("reason_codes") or [],
        },
        "semantics": judged.get("semantic"),
        "doubt_spans": spans,
        "evidence_ids": [x.get("id") for x in evidences],
        "status": judged.get("status"),
    }


def run_single(answer=None, claim=None, evidence=None, model_dir=None, source_id=None):
    text = str(claim or answer or "")
    claims = extract_claims(text, max_claims=12)
    if not claims:
        claims = [{"claim": text.strip(), "claim_start": 0, "claim_end": len(text), "score": 0,
                   "method": "whole_text", "offset_ok": True}]
    results = []
    for item in claims:
        result = compare_claim(item["claim"], evidence, model_dir=model_dir)
        result.update({"claim_start": item["claim_start"], "claim_end": item["claim_end"],
                       "offset_ok": item.get("offset_ok", True), "source_id": source_id})
        results.append(result)
    counts = {label: sum(1 for x in results if x.get("verdict") == label) for label in LABELS}
    verdict = "refutes" if counts["refutes"] else ("insufficient" if counts["insufficient"] else "supports")
    actual_methods = sorted({x.get("actual_method") for x in results if x.get("actual_method")})
    actual_claim = "MIXED" if len(actual_methods) > 1 else (actual_methods[0] if actual_methods else "RULE_HEURISTIC")
    return {
        "schema": "yuejian.claim_reliability.v1", "status": "COMPLETED",
        "input": {"answer": answer, "claim": claim, "source_id": source_id},
        "claims": results, "n_claims": len(results), "counts": counts, "verdict": verdict,
        "method": "claim_extract+qualifier+semantic_compare",
        "layers": {"answer_level": "NOT_PROVIDED", "claim_level": "EXPERIMENTAL_HEURISTIC" if not model_dir else "REAL_MODEL",
                   "actual_claim_level": actual_claim, "character_level": "doubt_spans_only"},
        "layer_methods": {
            "claim_extraction": "RULE_HEURISTIC",
            "qualifier": "RULE_HEURISTIC",
            "evidence_selection": "HEURISTIC_STRESS",
            "claim_verdict": actual_claim,
            "doubt_span": "RULE_HEURISTIC",
        },
        "model_status": "NOT_PROVIDED" if not model_dir else ("FAILED" if actual_claim == "RULE_HEURISTIC_FALLBACK" else "REAL_MODEL"),
        "limitations": ["heuristic extraction/verification is experimental without a real NLI model and gold labels",
                        "heuristic scores are uncalibrated review signals, not calibrated confidence",
                        "doubt spans are cues for review, not proof"],
    }


def evaluate_batch(rows, answer_field="answer", claim_field=None, evidence_field="evidence",
                   id_field="id", model_dir=None):
    items = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        rid = row.get(id_field, row.get("id"))
        answer = row.get(answer_field) if answer_field else None
        claim = row.get(claim_field) if claim_field else None
        evidence = row.get(evidence_field, row.get("context"))
        res = run_single(answer=answer, claim=claim, evidence=evidence,
                         model_dir=model_dir, source_id=rid)
        res["id"] = rid
        items.append(res)
    counts = {label: sum(1 for x in items if x.get("verdict") == label) for label in LABELS}
    offsets_ok = sum(1 for x in items for c in x.get("claims", []) if c.get("offset_ok"))
    offsets_total = sum(len(x.get("claims", [])) for x in items)
    method_counts = {}
    for item in items:
        for claim in item.get("claims") or []:
            method = claim.get("actual_method") or "RULE_HEURISTIC"
            method_counts[method] = method_counts.get(method, 0) + 1
    actual_claim = "MIXED" if len(method_counts) > 1 else (next(iter(method_counts)) if method_counts else "NOT_PROVIDED")
    return {
        "schema": "yuejian.claim_batch.v1", "status": "COMPLETED",
        "n_rows": len(items), "rows": items, "counts": counts,
        "offset_integrity": round(offsets_ok / offsets_total, 6) if offsets_total else None,
        "method": "claim_extract+qualifier+semantic_compare",
        "layers": {"answer_level": "NOT_PROVIDED",
                   "claim_level": "EXPERIMENTAL_HEURISTIC" if not model_dir else "REAL_MODEL",
                   "actual_claim_level": actual_claim,
                   "character_level": "doubt_spans_only"},
        "layer_methods": {
            "claim_extraction": "RULE_HEURISTIC",
            "qualifier": "RULE_HEURISTIC",
            "evidence_selection": "HEURISTIC_STRESS",
            "claim_verdict": actual_claim,
            "doubt_span": "RULE_HEURISTIC",
        },
        "layer_method_counts": method_counts,
        "limitations": ["batch claim verdicts are not gold accuracy without human claim-level labels",
                        "heuristic verdicts and doubt spans are uncalibrated review signals"],
    }


def error_taxonomy(items):
    out = {}
    for item in items or []:
        for claim in item.get("claims") or []:
            verdict = claim.get("verdict")
            reasons = claim.get("judgement_basis", {}).get("reason_codes") or []
            if verdict == "refutes":
                if any("QUANTITY" in x for x in reasons):
                    code = "claim_numeric_conflict"
                elif any("NEGATION" in x for x in reasons):
                    code = "claim_negation_conflict"
                elif any("TIME" in x or "PLACE" in x or "SCOPE" in x for x in reasons):
                    code = "claim_scope_mismatch"
                else:
                    code = "claim_contradicted"
            elif verdict == "insufficient":
                code = "lexical_overlap_not_support" if any("LEXICAL" in x for x in reasons) else "evidence_missing"
            else:
                code = "claim_supported"
            out[code] = out.get(code, 0) + 1
    return {"schema": "yuejian.claim_error_taxonomy.v1", "counts": out}
