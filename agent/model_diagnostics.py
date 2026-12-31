# -*- coding: utf-8 -*-
"""P14 model diagnostics over real evaluation runs.

Reads existing run artifacts only.  No model is trained or invented.  P14 adds
strict comparability checks, all-pairs diagnostics, configurable slices,
interactive sample rows and traceable recommendations while keeping the P13
``yuejian.model_diagnostics.v1`` envelope.
"""
from __future__ import annotations

import hashlib
import json
import os
from collections import Counter, defaultdict

from .contracts import AgentError
from . import eval_alignment


def _read_json(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _read_jsonl(path):
    out = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                out.append(json.loads(line))
    return out


def _flatten(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return "\n".join(_flatten(x) for x in value)
    if isinstance(value, dict):
        return str(value.get("text") or value.get("content") or value.get("value") or value)
    return str(value)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _find_predictions(run_dir, run):
    candidates = []
    for key in ("predictions", "prediction_file", "pred_path"):
        value = run.get(key)
        if isinstance(value, str):
            candidates.append(value if os.path.isabs(value) else os.path.join(run_dir, value))
    candidates.append(os.path.join(run_dir, "predictions.jsonl"))
    if isinstance(run.get("raw"), dict) and isinstance(run["raw"].get("predictions"), str):
        candidates.append(run["raw"]["predictions"])
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def _find_dataset(run_dir, run):
    value = run.get("dataset")
    if isinstance(value, str) and os.path.isfile(value):
        return value
    if isinstance(value, str) and not os.path.isabs(value):
        path = os.path.join(run_dir, value)
        if os.path.isfile(path):
            return path
    return None


def _confidence(row, probs):
    for key in ("confidence", "conf", "score"):
        value = row.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 0.0 <= float(value) <= 1.0:
            return float(value)
    if isinstance(probs, dict) and probs:
        try:
            return float(max(float(v) for v in probs.values()))
        except (TypeError, ValueError):
            return None
    if isinstance(probs, list) and probs:
        try:
            return float(max(float(v) for v in probs))
        except (TypeError, ValueError):
            return None
    return None


def _margin(row, probs):
    value = row.get("margin")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    vals = []
    if isinstance(probs, dict) and probs:
        vals = sorted((float(v) for v in probs.values()), reverse=True)
    elif isinstance(probs, list) and probs:
        vals = sorted((float(v) for v in probs), reverse=True)
    if len(vals) >= 2:
        return round(vals[0] - vals[1], 8)
    return None


def _load_text_map(dataset_path):
    if not dataset_path:
        return {}
    out = {}
    try:
        for row in _read_jsonl(dataset_path):
            rid = str(row.get("id"))
            item = {
                "claim": _flatten(row.get("claim") or row.get("question") or row.get("answer") or ""),
                "evidence": _flatten(row.get("evidence") or row.get("context") or ""),
                "language": row.get("language") or row.get("lang") or "unknown",
                "category": row.get("category") or row.get("task") or "unknown",
                "raw": row,
            }
            out.setdefault(rid, []).append(item)
    except (OSError, ValueError):
        return {}
    return out


def _pick_text(entries, occurrence=0):
    if not entries:
        return {}
    if 0 <= occurrence < len(entries):
        return entries[occurrence]
    return entries[0]


def load_run(run_dir):
    if not os.path.isdir(run_dir):
        raise AgentError("run directory not found: %s" % run_dir)
    run_path = os.path.join(run_dir, "run.json")
    if not os.path.isfile(run_path):
        raise AgentError("run.json not found: %s" % run_dir)
    run = _read_json(run_path)
    pred_path = _find_predictions(run_dir, run)
    if not pred_path:
        raise AgentError("predictions.jsonl not found for run: %s" % run_dir)
    rows = _read_jsonl(pred_path)
    dataset = _find_dataset(run_dir, run)
    text_map = _load_text_map(dataset)
    model = run.get("model") or {}
    label = model.get("name") or model.get("path") or run.get("model_id") or os.path.basename(run_dir)
    dataset_sha = run.get("dataset_sha256")
    if not dataset_sha and dataset:
        try:
            dataset_sha = _sha256(dataset)
        except OSError:
            dataset_sha = None
    normalized = []
    seen_ids = Counter()
    for row_index, row in enumerate(rows):
        rid = str(row.get("id"))
        occurrence = seen_ids[rid]
        seen_ids[rid] += 1
        gold = row.get("gold", row.get("reference", row.get("label")))
        pred = row.get("prediction", row.get("pred"))
        probs = row.get("probs", row.get("probabilities"))
        confidence = _confidence(row, probs)
        text = _pick_text(text_map.get(rid), occurrence)
        raw = dict(text.get("raw") or {})
        raw.update({k: v for k, v in row.items() if k not in raw})
        normalized.append({
            "id": rid,
            "row_key": rid if occurrence == 0 else "%s#%d" % (rid, occurrence),
            "row_index": row_index,
            "occurrence": occurrence,
            "gold": gold,
            "prediction": pred,
            "correct": gold is not None and pred is not None and str(gold) == str(pred),
            "confidence": confidence,
            "margin": _margin(row, probs),
            "probs": probs,
            "claim": text.get("claim", ""),
            "evidence": text.get("evidence", ""),
            "language": text.get("language", "unknown"),
            "category": text.get("category", "unknown"),
            "raw": raw,
        })
    return {"run_id": run.get("run_id") or os.path.basename(run_dir),
            "model": label, "run_dir": os.path.abspath(run_dir),
            "dataset": dataset, "dataset_sha256": dataset_sha,
            "rows": normalized, "kind": run.get("kind"), "metrics": run.get("metrics") or {},
            "source_run": run,
            "duplicate_ids": {k: v for k, v in Counter(r["id"] for r in normalized).items() if v > 1}}


def _overall(rows):
    scored = [r for r in rows if r["gold"] is not None and r["prediction"] is not None]
    total = len(rows)
    correct = sum(1 for r in scored if r["correct"])
    per_class = {}
    gold_labels = sorted({str(r["gold"]) for r in scored})
    all_labels = sorted({str(r["gold"]) for r in scored} | {str(r["prediction"]) for r in scored})
    for label in gold_labels:
        tp = sum(1 for r in scored if str(r["gold"]) == label and str(r["prediction"]) == label)
        fp = sum(1 for r in scored if str(r["gold"]) != label and str(r["prediction"]) == label)
        fn = sum(1 for r in scored if str(r["gold"]) == label and str(r["prediction"]) != label)
        p = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * rec / (p + rec) if p + rec else 0.0
        per_class[label] = {"precision": round(p, 6), "recall": round(rec, 6),
                            "f1": round(f1, 6), "support": sum(1 for r in scored if str(r["gold"]) == label)}
    macro_f1 = round(sum(per_class[x]["f1"] for x in gold_labels) / len(gold_labels), 6) if gold_labels else None
    confusion_rows = []
    matrix = []
    for gold_label in all_labels:
        counts = {}
        row_counts = []
        for pred_label in all_labels:
            n = sum(1 for r in scored if str(r["gold"]) == gold_label and str(r["prediction"]) == pred_label)
            counts[pred_label] = n
            row_counts.append(n)
        confusion_rows.append({"gold": gold_label, "support": sum(1 for r in scored if str(r["gold"]) == gold_label),
                               "counts": counts})
        matrix.append(row_counts)
    errors = Counter((str(r["gold"]), str(r["prediction"])) for r in scored if not r["correct"])
    error_breakdown = [{"gold": gold_label, "prediction": pred_label, "count": count}
                       for (gold_label, pred_label), count in errors.most_common()]
    return {"total": total, "dataset_total_rows": total, "valid_scored_rows": len(scored),
            "scored": len(scored), "coverage": round(len(scored) / total, 6) if total else 0.0,
            "accuracy": round(correct / len(scored), 6) if scored else None,
            "accuracy_valid": round(correct / len(scored), 6) if scored else None,
            "accuracy_full_as_wrong": round(correct / total, 6) if total else None,
            "macro_f1": macro_f1, "per_class": per_class, "label_set": all_labels,
            "confusion_matrix": {"labels": all_labels, "matrix": matrix, "rows": confusion_rows},
            "error_breakdown": error_breakdown,
            "missing_predictions": sum(1 for r in rows if r["prediction"] is None),
            "invalid_gold": sum(1 for r in rows if r["gold"] is None),
            "n_errors": len(scored) - correct}


def _comparability(runs):
    if not runs:
        return {"status": "EMPTY", "reasons": ["no runs"]}
    shas = {r.get("dataset_sha256") for r in runs if r.get("dataset_sha256")}
    id_counts = [Counter(x["id"] for x in r["rows"]) for r in runs]
    ids = [set(x) for x in id_counts]
    labels = [set(str(x["gold"]) for x in r["rows"] if x["gold"] is not None) for r in runs]
    kinds = {str(r.get("kind") or "unknown") for r in runs}
    reasons = []
    warnings = []
    if len(shas) > 1:
        reasons.append("dataset_sha256_mismatch")
    if shas == set():
        warnings.append("dataset_fingerprint_unavailable")
    if any(v > 1 for counts in id_counts for v in counts.values()):
        reasons.append("duplicate_sample_ids")
    intersection = set.intersection(*ids) if ids else set()
    union = set.union(*ids) if ids else set()
    if ids and any(x != ids[0] for x in ids[1:]):
        if intersection != union:
            warnings.append("sample_id_sets_differ")
        if not intersection:
            reasons.append("no_shared_sample_ids")
    if len(labels) > 1 and any(x != labels[0] for x in labels[1:]):
        warnings.append("gold_label_sets_differ")
    if len(kinds) > 1:
        reasons.append("task_kind_mismatch")
    status = "NOT_COMPARABLE" if reasons else ("COMPARABLE_WITH_WARNINGS" if warnings else "COMPARABLE")
    return {"status": status, "reasons": reasons, "warnings": warnings,
            "dataset_sha256": sorted(shas), "n_sample_union": len(union),
            "n_shared_samples": len(intersection),
            "gold_label_sets": [sorted(x) for x in labels], "kinds": sorted(kinds),
            "duplicate_sample_count": {str(r.get("run_id")): sum(1 for v in c.values() if v > 1)
                                        for r, c in zip(runs, id_counts)},
            "coverage": [round(len([x for x in r["rows"] if x["gold"] is not None and x["prediction"] is not None]) / len(r["rows"]), 6) if r["rows"] else 0.0 for r in runs]}


def _paired(rows_a, rows_b, model_a="A", model_b="B"):
    if any(v > 1 for v in Counter(r["id"] for r in rows_a).values()) or \
       any(v > 1 for v in Counter(r["id"] for r in rows_b).values()):
        return {"model_a": model_a, "model_b": model_b, "n": 0, "status": "BLOCKED_DUPLICATE_IDS",
                "acc_a": None, "acc_b": None, "delta_pp": None, "only_a_correct": 0,
                "only_b_correct": 0, "net_repair": 0, "net_degrade": 0,
                "fixed": 0, "regressed": 0, "net_change": 0,
                "mcnemar": {"p": None, "status": "BLOCKED_DUPLICATE_IDS"}}
    a = {r["row_key"]: r for r in rows_a}
    b = {r["row_key"]: r for r in rows_b}
    keys = sorted(set(a) & set(b))
    ca = [a[i]["correct"] for i in keys]
    cb = [b[i]["correct"] for i in keys]
    from ._tooling import tool_module
    mcnemar = tool_module("paired_test").mcnemar
    test = mcnemar(ca, cb)
    acc_a = sum(ca) / len(ca) if ca else None
    acc_b = sum(cb) / len(cb) if cb else None
    fixed = sum(1 for x, y in zip(ca, cb) if y and not x)
    regressed = sum(1 for x, y in zip(ca, cb) if x and not y)
    return {"model_a": model_a, "model_b": model_b, "n": len(keys),
            "acc_a": round(acc_a, 6) if acc_a is not None else None,
            "acc_b": round(acc_b, 6) if acc_b is not None else None,
            "delta_pp": round((acc_b - acc_a) * 100, 2) if acc_a is not None and acc_b is not None else None,
            "only_a_correct": regressed, "only_b_correct": fixed,
            "net_repair": fixed, "net_degrade": regressed,
            "fixed": fixed, "regressed": regressed, "net_change": fixed - regressed,
            "missing_a": len(set(b) - set(a)), "missing_b": len(set(a) - set(b)),
            "mcnemar": test}


def _slice_values(row, slice_fields):
    values = {}
    for field in slice_fields or []:
        if field == "label":
            values["label"] = row.get("gold")
        elif field == "length_bucket":
            n = len(str(row.get("claim") or ""))
            values["length_bucket"] = "short" if n < 40 else ("medium" if n < 120 else "long")
        else:
            raw = row.get("raw") or {}
            values[field] = raw.get(field, row.get(field))
    return values


def _weak_slices(rows, min_support=3, slice_fields=None):
    slice_fields = list(slice_fields or ["label", "language", "category", "length_bucket"])
    groups = defaultdict(lambda: {"n": 0, "errors": 0, "sample_ids": []})
    for r in rows:
        if r["gold"] is None or r["prediction"] is None:
            continue
        values = _slice_values(r, slice_fields)
        for field, value in values.items():
            key = "%s:%s" % (field, value if value is not None else "unknown")
            groups[key]["n"] += 1
            groups[key]["errors"] += 0 if r["correct"] else 1
            if not r["correct"] and len(groups[key]["sample_ids"]) < 20:
                groups[key]["sample_ids"].append(r.get("row_key") or r["id"])
    out = []
    for key, value in groups.items():
        if value["n"] < min_support:
            continue
        rate = value["errors"] / value["n"]
        if rate > 0:
            out.append({"slice": key, "n": value["n"], "errors": value["errors"],
                        "error_rate": round(rate, 6), "coverage": round(value["n"] / len(rows), 6),
                        "sample_ids": value["sample_ids"]})
    out.sort(key=lambda x: (-x["error_rate"], -x["n"]))
    return out[:60]


def _recommendations(high_conf, weak, paired):
    out = []
    if high_conf:
        ids = [x.get("sample_id") or x.get("id") for x in high_conf[:20]]
        out.append({"text": "先人工复核 %d 条高置信错误：优先检查标签、重复样本和证据口径。" % len(high_conf),
                    "sample_ids": ids, "metrics": {"high_confidence_errors": len(high_conf)},
                    "slice": None, "priority": "high", "action": "review_high_confidence_errors"})
    if weak:
        top = weak[0]
        out.append({"text": "薄弱切片 %s 错误率 %.1f%%，建议做定向数据补充或规则审计。" % (top["slice"], 100 * top["error_rate"]),
                    "sample_ids": top.get("sample_ids") or [], "metrics": {"n": top["n"], "errors": top["errors"]},
                    "slice": top["slice"], "priority": "medium", "action": "audit_weak_slice"})
    if paired and paired.get("mcnemar", {}).get("p", 1.0) < 0.05:
        out.append({"text": "两个模型在配对样本上存在显著差异（McNemar p=%.4f），可进入净收益复核。" % paired["mcnemar"]["p"],
                    "sample_ids": [], "metrics": {"p": paired["mcnemar"]["p"], "delta_pp": paired.get("delta_pp")},
                    "slice": None, "priority": "medium", "action": "review_paired_gain"})
    if not out:
        out.append({"text": "当前没有足够证据给出定向建议；先扩大真实样本或补充置信度字段。",
                    "sample_ids": [], "metrics": {}, "slice": None, "priority": "low", "action": "collect_more_data"})
    return out


def diagnose_runs(run_dirs, high_conf_threshold=0.9, weak_min_support=3,
                  sample_limit=1000, slice_fields=None):
    if not run_dirs:
        raise AgentError("at least one run directory is required")
    runs = [load_run(d if os.path.isdir(d) else str(d)) for d in run_dirs]
    summaries = []
    for run in runs:
        summaries.append({"run_id": run["run_id"], "model": run["model"],
                          "dataset": run["dataset"], "dataset_sha256": run["dataset_sha256"],
                          "overall": _overall(run["rows"]), "n_rows": len(run["rows"]),
                          "coverage": _overall(run["rows"])["coverage"]})
    all_ids = sorted({r["row_key"] for run in runs for r in run["rows"]})
    sample_index = {}
    for run in runs:
        for row in run["rows"]:
            entry = sample_index.setdefault(row["row_key"], {"id": row["id"], "row_key": row["row_key"],
                                                           "row_index": row.get("row_index"),
                                                           "gold": row["gold"],
                                                           "claim": row["claim"], "evidence": row["evidence"],
                                                           "language": row["language"], "category": row["category"],
                                                           "raw": row.get("raw") or {}})
            entry[run["model"]] = {"prediction": row["prediction"], "correct": row["correct"],
                                   "confidence": row["confidence"], "margin": row["margin"]}
    confidence_available = any(r["confidence"] is not None for run in runs for r in run["rows"])
    high_conf = []
    for run in runs:
        for row in run["rows"]:
            if not row["correct"] and row["confidence"] is not None and row["confidence"] >= high_conf_threshold:
                high_conf.append({"model": run["model"], "id": row["id"], "sample_id": row["row_key"],
                                  "row_key": row["row_key"], "gold": row["gold"], "prediction": row["prediction"],
                                  "confidence": row["confidence"], "margin": row["margin"],
                                  "claim": row["claim"], "evidence": row["evidence"]})
    high_conf.sort(key=lambda x: -x["confidence"])
    comparability = _comparability(runs)
    paired = None
    pairwise = []
    if len(runs) >= 2:
        for i in range(len(runs)):
            for j in range(i + 1, len(runs)):
                pair = _paired(runs[i]["rows"], runs[j]["rows"], runs[i]["model"], runs[j]["model"])
                pair["status"] = comparability["status"]
                pairwise.append(pair)
        paired = pairwise[0]
        if comparability["status"] == "NOT_COMPARABLE":
            paired = dict(paired, status="NOT_COMPARABLE", n=0, only_a_correct=0, only_b_correct=0,
                          net_repair=0, net_degrade=0, fixed=0, regressed=0, net_change=0,
                          acc_a=None, acc_b=None, delta_pp=None,
                          mcnemar={"p": None, "status": "NOT_COMPARABLE"})
    weak = _weak_slices(runs[0]["rows"], min_support=weak_min_support, slice_fields=slice_fields)
    samples = [sample_index[i] for i in all_ids]
    if sample_limit and len(samples) > int(sample_limit):
        samples = samples[:int(sample_limit)]
    recs = _recommendations(high_conf, weak, paired)
    return {
        "schema": "yuejian.model_diagnostics.v1",
        "diagnostics_version": "4.0",
        "status": "COMPLETED" if runs else "EMPTY",
        "models": summaries,
        "comparability": comparability,
        "paired": paired,
        "pairwise": pairwise,
        "samples": samples,
        "sample_total": len(all_ids),
        "sample_truncated": len(samples) < len(all_ids),
        "high_confidence_errors": high_conf[:100],
        "confidence_source": "available" if confidence_available else "confidence_unavailable",
        "weak_slices": weak,
        "recommendations": recs,
        "recommendations_text": [x["text"] for x in recs],
        "metric_definitions": {
            "coverage": "valid_scored_rows / dataset_total_rows; missing predictions are not dropped from the denominator",
            "accuracy_valid": "correct / valid_scored_rows",
            "accuracy_full_as_wrong": "correct / dataset_total_rows; missing/invalid predictions count as wrong",
            "trustworthy_pairing": "false when duplicate ids, gold conflicts or alignment ambiguity make row pairing unsafe",
        },
        "limitations": ["synthetic or fixture runs are not benchmark evidence",
                        "confidence unavailable means no high-confidence ranking was produced",
                        "paired statistics are suppressed when comparability is NOT_COMPARABLE",
                        "P14 historical runs without alignment remain legacy artifacts and are not silently re-scored"],
    }
