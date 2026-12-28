# -*- coding: utf-8 -*-
"""Error diagnosis from real evaluation artifacts."""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict

from .contracts import AgentError


def _samples(path):
    if not path or not os.path.isfile(path):
        return {}
    out = {}
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                r = json.loads(line)
                out[str(r.get("id"))] = r
    return out


def _text(row):
    ev = row.get("evidence") or row.get("context") or []
    if isinstance(ev, str):
        ev = [ev]
    parts = [e.get("text", "") if isinstance(e, dict) else str(e) for e in ev]
    answer = row.get("claim") or row.get("answer") or ""
    return {"claim": str(answer)[:400], "evidence": " | ".join(str(x)[:300] for x in parts)[:500]}


def diagnose_relation_report(report_path, samples_path=None, max_examples=20):
    if not os.path.isfile(report_path):
        raise AgentError("report not found: %s" % report_path)
    with open(report_path, encoding="utf-8") as fh:
        data = json.load(fh)
    items = data.get("items")
    if not isinstance(items, dict) or not items:
        raise AgentError("report has no items; cannot diagnose")
    sm = _samples(samples_path)
    confusion = Counter()
    by_gold = defaultdict(lambda: Counter())
    errors = []
    for sid, item in items.items():
        gold = item.get("reference")
        pred = item.get("prediction")
        if gold is None:
            continue
        confusion[(gold, pred)] += 1
        by_gold[gold][pred] += 1
        if gold != pred:
            rec = {"id": sid, "gold": gold, "prediction": pred}
            if sid in sm:
                rec.update(_text(sm[sid]))
            errors.append(rec)
    supports_errors = sum(1 for e in errors if e["gold"] == "supports")
    dominant = None
    if confusion:
        (dominant_gold, dominant_pred), count = max(confusion.items(), key=lambda kv: kv[1] if kv[0][0] != kv[0][1] else 0)
        if dominant_gold != dominant_pred:
            dominant = {"gold": dominant_gold, "predicted_as": dominant_pred, "count": count,
                        "share_of_errors": round(count / max(1, len(errors)), 4)}
    gold_counts = {g: sum(c.values()) for g, c in by_gold.items()}
    pred_counts = Counter(v["prediction"] for v in items.values())
    return {
        "source": report_path,
        "n_items": len(items),
        "n_errors": len(errors),
        "accuracy_from_items": round(sum(1 for v in items.values() if v.get("reference") == v.get("prediction")) / len(items), 6),
        "confusion": {"%s->%s" % k: v for k, v in sorted(confusion.items())},
        "gold_counts": gold_counts,
        "pred_counts": dict(pred_counts),
        "dominant_error": dominant,
        "supports_errors": supports_errors,
        "errors": errors[:max_examples],
        "recommendations": [
            "优先检查 supports 召回：统计 supports→insufficient / supports→refutes 的错误切片",
            "对高置信错误单独抽样人工复核，不要用总体 accuracy 掩盖类别召回",
            "若继续提升，先做数据/标签审计，再考虑训练；不得在未被授权时启动训练",
        ],
    }


def compare_reports(paths):
    out = {}
    for name, path in paths.items():
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        out[name] = {k: d.get(k) for k in ("macro_f1", "coverage", "scored", "per_class", "class_counts")}
    return out


def _span_pairs(value):
    if value is None:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except Exception:
            return []
    out = []
    for item in value:
        if isinstance(item, dict):
            out.append((int(item["start"]), int(item["end"])))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            out.append((int(item[0]), int(item[1])))
    return out


def _char_set(pairs):
    out = set()
    for start, end in pairs:
        out.update(range(max(0, start), max(0, end)))
    return out


def diagnose_span_predictions(gold_path, pred_path, max_examples=20):
    """Boundary-level diagnosis for char-span predictions (read-only)."""
    if not os.path.isfile(gold_path) or not os.path.isfile(pred_path):
        raise AgentError("gold or prediction file not found")
    gold = _samples(gold_path)
    pred = _samples(pred_path)
    rows = []
    total_f1 = 0.0
    missed_chars = 0
    over_chars = 0
    for sid, g in gold.items():
        gc = _char_set(_span_pairs(g.get("gold_spans") if "gold_spans" in g else g.get("spans")))
        p = pred.get(sid) or {}
        pc = _char_set(_span_pairs(p.get("spans")))
        tp = len(gc & pc)
        fp = len(pc - gc)
        fn = len(gc - pc)
        f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 1.0
        total_f1 += f1
        missed_chars += fn
        over_chars += fp
        if f1 < 1.0 or p.get("status") in ("failed", "partial", "unknown"):
            rows.append({
                "id": sid, "status": p.get("status", "unknown"),
                "gold_spans": _span_pairs(g.get("gold_spans") if "gold_spans" in g else g.get("spans")),
                "pred_spans": _span_pairs(p.get("spans")), "char_tp": tp, "char_fp": fp,
                "char_fn": fn, "f1": round(f1, 6),
                "answer": str(g.get("answer") or g.get("text") or "")[:300],
            })
    rows.sort(key=lambda r: (r["f1"], -r["char_fn"]))
    return {
        "source_gold": gold_path, "source_pred": pred_path,
        "n_rows": len(gold), "n_errors": len(rows),
        "mean_char_f1": round(total_f1 / max(1, len(gold)), 6),
        "perfect_rows": sum(1 for sid, g in gold.items()
                            if _char_set(_span_pairs(g.get("gold_spans") if "gold_spans" in g else g.get("spans")))
                            == _char_set(_span_pairs((pred.get(sid) or {}).get("spans")))),
        "missed_chars": missed_chars, "overpredicted_chars": over_chars,
        "examples": rows[:max_examples],
        "recommendations": [
            "先看 boundary 错误：漏标字符 vs 多标字符要分开统计",
            "检查模型 prompt / 最大长度 / positive_label 是否与训练一致",
            "小样本 slice 只能作为接入诊断，不能当作正式质量结论",
        ],
    }
