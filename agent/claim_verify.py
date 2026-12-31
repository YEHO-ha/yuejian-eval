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
    overlap = _overlap(claim, evidence_text)
    c_nums = _numbers(claim)
    e_vals = {round(v, 6) for _, _, v, _ in _numbers(evidence_text)}
    missing_numbers = [(a, b, v, s) for (a, b, v, s) in c_nums if round(v, 6) not in e_vals]
    c_neg = bool(re.search(r"(?:不|沒|没|無|无|未|非|否|not|never|no)", claim, re.I))
    e_neg = bool(re.search(r"(?:不|沒|没|無|无|未|非|否|not|never|no)", evidence_text, re.I))
    if missing_numbers:
        verdict, reason = "refutes", "number_missing_from_evidence"
    elif c_neg != e_neg and overlap >= 0.20:
        verdict, reason = "refutes", "negation_polarity_mismatch"
    elif overlap >= 0.75:
        verdict, reason = "supports", "high_lexical_overlap"
    else:
        verdict, reason = "insufficient", "insufficient_evidence_overlap"
    scores = {"supports": round(overlap, 6), "refutes": round(max(0.0, 1.0 - overlap) if verdict == "refutes" else 0.0, 6),
              "insufficient": round(max(0.0, 1.0 - overlap), 6)}
    return {"status": "COMPLETED", "verdict": verdict, "confidence": round(max(scores.values()), 6),
            "scores": scores, "method": "EXPERIMENTAL_HEURISTIC", "experimental": True,
            "reason": reason, "missing_numbers": [x[3] for x in missing_numbers]}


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
    if not str(evidence_text).strip():
        judged = {"status": "COMPLETED", "verdict": "insufficient", "confidence": 0.0,
                  "scores": {"supports": 0.0, "refutes": 0.0, "insufficient": 1.0},
                  "method": "EXPERIMENTAL_HEURISTIC", "experimental": True, "reason": "no_evidence"}
    elif model_dir:
        judged = _nli(claim, evidence_text, model_dir)
        if judged.get("status") != "COMPLETED":
            judged = _heuristic(claim, evidence_text)
            judged["model_note"] = model_dir
    else:
        judged = _heuristic(claim, evidence_text)
    spans = _doubt_spans(claim, evidence_text, judged.get("verdict"), qualifiers)
    return {
        "schema": "yuejian.claim_verification.v1",
        "claim": claim,
        "evidence_used": evidences,
        "qualifiers": qualifiers,
        "verdict": judged.get("verdict"),
        "confidence": judged.get("confidence"),
        "scores": judged.get("scores"),
        "method": judged.get("method"),
        "experimental": bool(judged.get("experimental")),
        "reason": judged.get("reason"),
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
    return {
        "schema": "yuejian.claim_reliability.v1", "status": "COMPLETED",
        "input": {"answer": answer, "claim": claim, "source_id": source_id},
        "claims": results, "n_claims": len(results), "counts": counts, "verdict": verdict,
        "method": "claim_extract+qualifier+evidence_compare",
        "layers": {"answer_level": "NOT_PROVIDED", "claim_level": "EXPERIMENTAL_HEURISTIC" if not model_dir else "REAL_MODEL",
                   "character_level": "doubt_spans_only"},
        "limitations": ["heuristic extraction/verification is experimental without a real NLI model and gold labels",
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
    return {
        "schema": "yuejian.claim_batch.v1", "status": "COMPLETED",
        "n_rows": len(items), "rows": items, "counts": counts,
        "offset_integrity": round(offsets_ok / offsets_total, 6) if offsets_total else None,
        "method": "claim_extract+qualifier+evidence_compare",
        "layers": {"answer_level": "NOT_PROVIDED",
                   "claim_level": "REAL_MODEL" if model_dir else "EXPERIMENTAL_HEURISTIC",
                   "character_level": "doubt_spans_only"},
        "limitations": ["batch claim verdicts are not gold accuracy without human claim-level labels"],
    }


def error_taxonomy(items):
    out = {}
    for item in items or []:
        for claim in item.get("claims") or []:
            verdict = claim.get("verdict")
            method = claim.get("method")
            if verdict == "refutes":
                code = "claim_contradicted" if method == "REAL_MODEL" else "claim_unsupported_or_contradicted"
            elif verdict == "insufficient":
                code = "evidence_missing"
            else:
                code = "claim_supported"
            out[code] = out.get(code, 0) + 1
    return {"schema": "yuejian.claim_error_taxonomy.v1", "counts": out}
