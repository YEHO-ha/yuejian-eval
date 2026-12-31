# -*- coding: utf-8 -*-
"""P15 optional YueJian specialty pipeline.

It composes the project's claim extraction, qualifier, evidence selection,
three-state relation and doubt-localization components.  A real local HF model
is used only when explicitly configured; otherwise every stage reports its
actual rule fallback.  Status inspection never loads model weights.
"""
from __future__ import annotations

import hashlib
import json
import os
import time

from . import claim_extract, qualifier, claim_semantics, claim_verify, yuejian_config

STAGE_NAMES = ("claim_extractor", "qualifier", "evidence_selector", "relation_verifier", "doubt_localizer")
STAGE_LABELS = {
    "claim_extractor": "声明抽取",
    "qualifier": "限定分析",
    "evidence_selector": "证据选择",
    "relation_verifier": "三态核验",
    "doubt_localizer": "字符疑点定位",
}


def _sha256(path, limit=None):
    if not path or not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _weight_path(model_dir):
    try:
        names = [n for n in os.listdir(model_dir)
                 if n.endswith((".safetensors", ".bin", ".ckpt", ".pt", ".pth"))]
    except OSError:
        return None
    names.sort(key=lambda x: (0 if x.endswith(".safetensors") else 1, x))
    return os.path.join(model_dir, names[0]) if names else None


def _label_order(stage_cfg, model_dir):
    explicit = stage_cfg.get("label_order") or stage_cfg.get("labels")
    if isinstance(explicit, list) and explicit:
        return [str(x) for x in explicit], "explicit_config"
    for name in ("yuejian_manifest.json", "manifest.json", "label_map.json"):
        path = os.path.join(model_dir or "", name)
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8-sig") as fh:
                    data = json.load(fh)
                values = data.get("label_order") or data.get("labels") or data.get("id2label")
                if isinstance(values, dict):
                    values = [values.get(str(i), values.get(i)) for i in range(len(values))]
                if isinstance(values, list) and values:
                    return [str(x) for x in values], name
            except (OSError, ValueError):
                pass
    return None, None


def inspect_stage(stage, cfg=None, compute_sha=False):
    cfg = cfg or yuejian_config.load_config()
    stage_cfg = dict((cfg.get("stages") or {}).get(stage) or {})
    out = {
        "stage": stage,
        "display_name": STAGE_LABELS.get(stage, stage),
        "configured_type": stage_cfg.get("type") or "rule",
        "status": "RULE_FALLBACK",
        "actual_method": "RULE_HEURISTIC",
        "version": stage_cfg.get("version") or cfg.get("version") or "1.0.0b5",
        "path": stage_cfg.get("path") or "",
        "model_sha256": None,
        "config_sha256": None,
        "labels": None,
        "label_order": None,
        "label_order_source": None,
    }
    if stage in ("claim_extractor", "qualifier", "doubt_localizer") and stage_cfg.get("type", "rule") == "rule":
        out["status"] = "RULE_FALLBACK"
        out["actual_method"] = "RULE_HEURISTIC"
        return out
    if stage == "evidence_selector" and stage_cfg.get("type", "heuristic") == "heuristic":
        out["status"] = "HEURISTIC"
        out["actual_method"] = "HEURISTIC_STRESS"
        return out
    model_dir = stage_cfg.get("path") or ""
    if not model_dir or not os.path.isdir(model_dir):
        out["status"] = "MISSING_MODEL"
        out["reason"] = "model path does not exist"
        return out
    try:
        from .model_adapters import HFClassificationAdapter
        info = HFClassificationAdapter().inspect(model_dir)
    except Exception as exc:
        out["status"] = "INCOMPATIBLE_MODEL"
        out["reason"] = str(exc)
        return out
    labels = [str(x) for x in (info.get("labels") or [])]
    order, source = _label_order(stage_cfg, model_dir)
    out.update({"labels": labels, "label_order": order, "label_order_source": source,
                "weights": info.get("weights") or [], "tokenizer_files": info.get("tokenizer_files") or []})
    if compute_sha:
        wp = _weight_path(model_dir)
        out["model_sha256"] = _sha256(wp)
        cp = os.path.join(model_dir, "config.json")
        out["config_sha256"] = _sha256(cp)
    if not labels:
        out["status"] = "INCOMPATIBLE_MODEL"
        out["reason"] = "config has no labels"
        return out
    if stage == "relation_verifier" and not order:
        out["status"] = "LABEL_ORDER_REQUIRED"
        out["reason"] = "explicit label_order is required; nominal id2label may not match training order"
        return out
    out["status"] = "AVAILABLE_NOT_RUN"
    out["actual_method"] = "NOT_RUN"
    return out


def _apply_override(cfg, model_dir=None, label_order=None):
    """Return a copy with an explicit relation-model override.

    The override is only a per-request view; it does not silently persist a
    model path or a label order.
    """
    if not model_dir and not label_order:
        return cfg
    import copy
    out = copy.deepcopy(cfg)
    stage = out.setdefault("stages", {}).setdefault("relation_verifier", {})
    if model_dir:
        stage["type"] = "hf_local"
        stage["path"] = os.path.abspath(os.path.expanduser(str(model_dir)))
    if label_order:
        stage["label_order"] = [str(x) for x in label_order]
    return out


def pipeline_status(cfg=None, compute_sha=False, model_dir=None, label_order=None):
    cfg = cfg or yuejian_config.load_config()
    cfg = _apply_override(cfg, model_dir=model_dir, label_order=label_order)
    stages = {name: inspect_stage(name, cfg=cfg, compute_sha=compute_sha) for name in STAGE_NAMES}
    relation = stages["relation_verifier"]
    overall = "READY" if relation["status"] == "AVAILABLE_NOT_RUN" else "PARTIAL_RULE_ONLY"
    return {
        "schema": "yuejian.specialty.status.v1",
        "version": cfg.get("version") or "1.0.0b5",
        "enabled": bool(cfg.get("enabled")),
        "overall_status": overall,
        "config_path": cfg.get("config_path"),
        "stages": stages,
        "limitations": cfg.get("limitations") or [],
    }


def _predict_real_relation(claim, evidence, stage_cfg):
    from .model_adapters import HFClassificationAdapter
    path = stage_cfg.get("path")
    info = HFClassificationAdapter().inspect(path)
    labels = [str(x) for x in (info.get("labels") or [])]
    order, source = _label_order(stage_cfg, path)
    if not order:
        raise RuntimeError("LABEL_ORDER_REQUIRED")
    result = HFClassificationAdapter().predict(
        [{"id": "claim", "claim": claim, "evidence": evidence}], path,
        batch_size=1, max_length=int(stage_cfg.get("max_length") or 384),
        device=stage_cfg.get("device") or "cpu")
    row = (result.get("rows") or [{}])[0]
    scores = list(row.get("scores") or [])
    if len(scores) != len(order):
        raise RuntimeError("MODEL_OUTPUT_SHAPE_MISMATCH")
    idx = max(range(len(scores)), key=lambda i: scores[i])
    state = _state_from_label(order[idx])
    return {
        "verdict": state,
        "scores": {order[i]: float(scores[i]) for i in range(len(order))},
        "confidence_raw": float(scores[idx]),
        "label_order": order,
        "label_order_source": source,
        "actual_method": "REAL_NLI_MODEL",
        "model_status": "REAL_MODEL",
        "calibration_status": "RAW_MODEL_SCORE_UNCALIBRATED",
    }


def _state_from_label(label):
    low = str(label or "").lower()
    if any(x in low for x in ("support", "entail", "true")):
        return "supports"
    if any(x in low for x in ("refut", "contradict", "false")):
        return "refutes"
    return "insufficient"


def run_pipeline(claim, evidence, cfg=None, use_model=None, model_dir=None, label_order=None):
    cfg = cfg or yuejian_config.load_config()
    cfg = _apply_override(cfg, model_dir=model_dir, label_order=label_order)
    stage_cfg = dict((cfg.get("stages") or {}).get("relation_verifier") or {})
    if use_model is None:
        use_model = bool(model_dir) or (bool(cfg.get("enabled")) and stage_cfg.get("type") == "hf_local")
    base = claim_verify.compare_claim(claim, evidence, model_dir=None)
    semantic = base.get("semantics") or claim_semantics.compare_semantics(claim, evidence)
    model_info = None
    if use_model and stage_cfg.get("path"):
        try:
            model_info = _predict_real_relation(claim, evidence, stage_cfg)
            base["verdict"] = model_info["verdict"]
            base["method"] = "REAL_NLI_MODEL"
            base["actual_method"] = "REAL_NLI_MODEL"
            base["model_status"] = "REAL_MODEL"
            base["scores"] = model_info["scores"]
            base["confidence"] = None
            base["score_type"] = "RAW_MODEL_SCORE_UNCALIBRATED"
            base["calibration_status"] = model_info["calibration_status"]
        except Exception as exc:
            base["actual_method"] = "RULE_HEURISTIC_FALLBACK"
            base["model_status"] = "FAILED"
            base["fallback_reason"] = str(exc)
    claims = claim_extract.extract_claims(claim, max_claims=12) or [
        {"claim": claim, "claim_start": 0, "claim_end": len(claim), "offset_ok": True, "method": "whole_text"}]
    q = qualifier.analyze(claim)
    stages = {
        "claim_extractor": {"stage": "claim_extractor", "display_name": STAGE_LABELS["claim_extractor"],
                            "status": "COMPUTED", "actual_method": "RULE_HEURISTIC",
                            "claims": claims, "n_claims": len(claims)},
        "qualifier": {"stage": "qualifier", "display_name": STAGE_LABELS["qualifier"],
                      "status": "COMPUTED", "actual_method": "RULE_HEURISTIC", "report": q},
        "evidence_selector": {"stage": "evidence_selector", "display_name": STAGE_LABELS["evidence_selector"],
                              "status": "COMPUTED", "actual_method": "HEURISTIC_STRESS",
                              "evidence_used": base.get("evidence_used") or []},
        "relation_verifier": {"stage": "relation_verifier", "display_name": STAGE_LABELS["relation_verifier"],
                              "status": "COMPUTED", "actual_method": base.get("actual_method"),
                              "model_status": base.get("model_status") or "NOT_PROVIDED",
                              "model": model_info, "score_type": base.get("score_type")},
        "doubt_localizer": {"stage": "doubt_localizer", "display_name": STAGE_LABELS["doubt_localizer"],
                            "status": "COMPUTED", "actual_method": "RULE_HEURISTIC",
                            "spans": base.get("doubt_spans") or []},
    }
    return {
        "schema": "yuejian.specialty.pipeline.v1",
        "status": "COMPLETED",
        "claim": claim,
        "evidence": evidence,
        "verdict": base.get("verdict"),
        "review_status": base.get("review_status"),
        "confidence": base.get("confidence"),
        "score_type": base.get("score_type"),
        "actual_method": base.get("actual_method"),
        "model_status": base.get("model_status") or "NOT_PROVIDED",
        "fallback_reason": base.get("fallback_reason"),
        "semantics": semantic,
        "judgement_basis": base.get("judgement_basis"),
        "doubt_spans": base.get("doubt_spans") or [],
        "stages": stages,
        "limitations": ["rule stages are not calibrated confidence",
                        "real HF model is optional and must be configured explicitly",
                        "raw model scores are not calibrated probabilities"],
    }


def compare_baseline(rows, cfg=None, use_model=True, model_dir=None, label_order=None):
    cfg = cfg or yuejian_config.load_config()
    cfg = _apply_override(cfg, model_dir=model_dir, label_order=label_order)
    out = []
    for row in rows or []:
        claim = row.get("claim") or row.get("answer") or ""
        evidence = row.get("evidence") or row.get("context") or ""
        baseline = run_pipeline(claim, evidence, cfg=cfg, use_model=False)
        model = run_pipeline(claim, evidence, cfg=cfg, use_model=use_model)
        out.append({"id": row.get("id"), "claim": claim, "evidence": evidence,
                    "gold": row.get("gold"), "baseline": baseline, "model": model})
    return {"schema": "yuejian.specialty.comparison.v1",
            "n_rows": len(out), "rows": out,
            "baseline_method": "RULE_HEURISTIC",
            "model_method": out[0]["model"]["actual_method"] if out else "NOT_RUN",
            "status": "COMPLETED" if out else "EMPTY"}
