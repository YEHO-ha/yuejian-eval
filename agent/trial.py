# -*- coding: utf-8 -*-
"""Human-trial packet validation and scoring.

This module never invents human feedback. It only validates a real packet and
scores responses that a human reviewer has actually filled in.
"""
from __future__ import annotations

import json
import os

from .contracts import AgentError

VALID_RELATIONS = {"supports", "refutes", "insufficient", "uncertain"}


def load_packet(path):
    if not os.path.isfile(path):
        raise AgentError("trial packet not found: %s" % path)
    with open(path, encoding="utf-8-sig") as fh:
        packet = json.load(fh)
    validate_packet(packet)
    return packet


def validate_packet(packet):
    if not isinstance(packet, dict) or not isinstance(packet.get("cases"), list) or not packet["cases"]:
        raise AgentError("trial packet must contain a non-empty cases list")
    seen = set()
    for index, case in enumerate(packet["cases"]):
        if not isinstance(case, dict):
            raise AgentError("case %d must be an object" % index)
        cid = case.get("case_id")
        if not cid:
            raise AgentError("case %d missing case_id" % index)
        if cid in seen:
            raise AgentError("duplicate case_id: %s" % cid)
        seen.add(cid)
        if not isinstance(case.get("claim"), str) or not isinstance(case.get("evidence"), str):
            raise AgentError("case %s must have string claim and evidence" % cid)
        for key in ("model_a", "model_b"):
            model = case.get(key)
            if not isinstance(model, dict) or "prediction" not in model:
                raise AgentError("case %s missing %s prediction" % (cid, key))
        if "review_fields" not in case or not isinstance(case["review_fields"], dict):
            raise AgentError("case %s missing review_fields" % cid)
    return True


def _normalise_responses(responses):
    if isinstance(responses, dict):
        return responses
    out = {}
    if isinstance(responses, list):
        for item in responses:
            if isinstance(item, dict) and item.get("case_id"):
                out[item["case_id"]] = item
    return out


def score_responses(packet, responses):
    """Score only completed human responses against the packet's expected labels."""
    validate_packet(packet)
    responses = _normalise_responses(responses or {})
    scored = []
    missing = []
    for case in packet["cases"]:
        cid = case["case_id"]
        response = responses.get(cid)
        fields = (response or {}).get("review_fields", response or {})
        human = (fields or {}).get("human_relation", "").strip().lower()
        if not human:
            missing.append(cid)
            continue
        if human not in VALID_RELATIONS:
            raise AgentError("case %s has invalid human_relation: %s" % (cid, human))
        expected = (case.get("expected_relation") or "").strip().lower()
        scored.append({
            "case_id": cid,
            "human_relation": human,
            "expected_relation": expected,
            "human_correct": (human == expected) if expected else None,
            "model_a_prediction": case["model_a"]["prediction"],
            "model_a_correct": case["model_a"]["prediction"] == expected if expected else None,
            "model_b_prediction": case["model_b"]["prediction"],
            "model_b_correct": case["model_b"]["prediction"] == expected if expected else None,
            "human_model_a_agree": human == case["model_a"]["prediction"],
            "human_model_b_agree": human == case["model_b"]["prediction"],
        })
    n = len(scored)
    summary = {
        "n_cases": len(packet["cases"]),
        "n_scored": n,
        "n_missing": len(missing),
        "missing_case_ids": missing,
        "human_accuracy": (sum(1 for r in scored if r["human_correct"]) / n) if n else None,
        "model_a_accuracy": (sum(1 for r in scored if r["model_a_correct"]) / n) if n else None,
        "model_b_accuracy": (sum(1 for r in scored if r["model_b_correct"]) / n) if n else None,
        "human_model_a_agreement": (sum(1 for r in scored if r["human_model_a_agree"]) / n) if n else None,
        "human_model_b_agreement": (sum(1 for r in scored if r["human_model_b_agree"]) / n) if n else None,
    }
    return {"summary": summary, "cases": scored}


def write_score(packet, responses, out_path):
    result = score_responses(packet, responses)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result
