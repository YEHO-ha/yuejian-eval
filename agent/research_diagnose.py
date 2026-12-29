# -*- coding: utf-8 -*-
"""Traceable research-diagnostic helpers.

Every function consumes real prediction/label files or explicit run configs and
returns counts, IDs and metric values.  No LLM is used to assign causes; when the
required evidence (e.g. continuous scores for an FPR curve) is absent, the result
is marked BLOCKED instead of guessed.
"""
from __future__ import annotations

import json
import math
import os
from collections import Counter, defaultdict

from .contracts import AgentError


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError as exc:
                raise AgentError("row %d is not JSON: %s" % (lineno, exc))
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def _safe_div(num, den):
    return num / den if den else 0.0


def classification_metrics(rows, gold_key="gold", pred_key="prediction"):
    pairs = [(str(r.get(gold_key)), str(r.get(pred_key))) for r in rows
             if r.get(gold_key) is not None and r.get(pred_key) is not None]
    total = len(pairs)
    correct = sum(1 for g, p in pairs if g == p)
    per = {}
    for label in sorted(set(g for g, _ in pairs) | set(p for _, p in pairs)):
        tp = sum(1 for g, p in pairs if g == label and p == label)
        fp = sum(1 for g, p in pairs if g != label and p == label)
        fn = sum(1 for g, p in pairs if g == label and p != label)
        per[label] = {"support": sum(1 for g, _ in pairs if g == label),
                      "precision": round(_safe_div(tp, tp + fp), 6),
                      "recall": round(_safe_div(tp, tp + fn), 6),
                      "f1": round(_safe_div(2 * tp, 2 * tp + fp + fn), 6)}
    return {"n": total, "accuracy": round(_safe_div(correct, total), 6),
            "macro_f1": round(sum(v["f1"] for v in per.values()) / len(per), 6) if per else None,
            "per_class": per,
            "confusion": {"%s->%s" % (g, p): sum(1 for x, y in pairs if x == g and y == p)
                          for g in sorted(set(x for x, _ in pairs)) for p in sorted(set(y for _, y in pairs))}}


def _mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def compare_models(model_rows):
    """Compare same-row predictions for named models.

    model_rows: {model_name: [{"id","gold","prediction"}, ...]}
    Returns per-model metrics and pairwise fix/regress counts; requires exact ID alignment.
    """
    names = list(model_rows)
    if len(names) < 2:
        raise AgentError("compare_models needs at least two models")
    keyed = {}
    for name in names:
        keyed[name] = {str(r.get("id")): r for r in model_rows[name]}
    ids = set(keyed[names[0]])
    if any(set(keyed[n]) != ids for n in names):
        raise AgentError("model prediction IDs are not identical; cannot pair")
    out = {"n": len(ids), "models": {}, "pairwise": {}}
    for name in names:
        rows = [keyed[name][i] for i in sorted(ids)]
        out["models"][name] = classification_metrics(rows)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            fixed = regressed = 0
            for sid in ids:
                ga = str(keyed[a][sid].get("gold"))
                pa = str(keyed[a][sid].get("prediction"))
                pb = str(keyed[b][sid].get("prediction"))
                if ga == pb and ga != pa:
                    fixed += 1
                elif ga == pa and ga != pb:
                    regressed += 1
            out["pairwise"]["%s->%s" % (a, b)] = {
                "fixed": fixed, "regressed": regressed, "net": fixed - regressed,
                "mcnemar_exact_p": round(_mcnemar_exact(regressed, fixed), 10),
                "direction": "b_better" if fixed > regressed else ("a_better" if regressed > fixed else "tie"),
            }
    return out


def protocol_audit(configs):
    """Compare explicit run configs for template/length/positive-label/weight evidence."""
    if not isinstance(configs, dict) or len(configs) < 1:
        raise AgentError("protocol_audit needs a model config mapping")
    fields = ("max_length", "calibration_max_length", "positive_label", "template", "weights_sha256")
    result = {"models": {}, "mismatches": []}
    for name, cfg in configs.items():
        if not isinstance(cfg, dict):
            raise AgentError("config for %s must be an object" % name)
        result["models"][name] = {f: cfg.get(f) for f in fields}
    names = list(configs)
    for f in fields:
        vals = {name: result["models"][name].get(f) for name in names}
        distinct = {repr(v) for v in vals.values() if v is not None}
        if len(distinct) > 1:
            result["mismatches"].append({"field": f, "values": vals})
    result["status"] = "mismatch" if result["mismatches"] else "consistent"
    return result


def false_alarm_audit(rows, answer_key="answer", gold_spans_key="gold_spans", pred_spans_key="spans",
                      max_examples=20):
    """Audit clean-row false alarms and whether predicted spans equal the dataset answer field."""
    clean = [r for r in rows if not (r.get(gold_spans_key) or [])]
    false_alarms = []
    exact_answer = 0
    one_word = 0
    for row in clean:
        spans = row.get(pred_spans_key) or []
        if not spans:
            continue
        answer = str(row.get(answer_key) or "")
        texts = [str(s.get("text")) if isinstance(s, dict) else str(s) for s in spans]
        if answer and any(t.strip() == answer.strip() for t in texts):
            exact_answer += 1
        if any(len(t.split()) == 1 for t in texts):
            one_word += 1
        false_alarms.append({"id": row.get("id"), "answer": answer[:120],
                             "pred_texts": [t[:120] for t in texts]})
    return {"n_clean": len(clean), "n_false_alarm_rows": len(false_alarms),
            "exact_answer_match_rows": exact_answer,
            "one_word_span_rows": one_word,
            "rate_false_alarm_rows": round(_safe_div(len(false_alarms), len(clean)), 6),
            "examples": false_alarms[:max_examples]}


def fpr_operating_points(rows, score_key="score", gold_key="gold", budgets=(0.05, 0.10, 0.20)):
    """Equal-FPR curve if continuous scores exist; otherwise return an explicit BLOCKED."""
    scored = [r for r in rows if isinstance(r.get(score_key), (int, float)) and r.get(gold_key) is not None]
    if not scored or len(scored) != len(rows):
        return {"status": "blocked_no_continuous_scores", "reason":
                "all rows need finite score and gold; span outputs without probabilities cannot support equal-FPR claims",
                "n_rows": len(rows), "n_scored": len(scored)}
    # higher score = positive; choose threshold at each target clean FPR
    clean_scores = sorted([float(r[score_key]) for r in scored if int(r[gold_key]) == 0], reverse=True)
    out = []
    for budget in budgets:
        if clean_scores:
            idx = min(len(clean_scores) - 1, max(0, int(math.ceil(budget * len(clean_scores))) - 1))
            threshold = clean_scores[idx]
        else:
            threshold = 0.0
        chosen = [r for r in scored if float(r[score_key]) >= threshold]
        tp = sum(1 for r in chosen if int(r[gold_key]) == 1)
        fp = sum(1 for r in chosen if int(r[gold_key]) == 0)
        fn = sum(1 for r in scored if int(r[gold_key]) == 1 and float(r[score_key]) < threshold)
        precision = _safe_div(tp, tp + fp)
        recall = _safe_div(tp, tp + fn)
        out.append({"target_fpr": budget, "threshold": threshold, "empirical_fpr": round(_safe_div(fp, len(clean_scores)), 6),
                    "precision": round(precision, 6), "recall": round(recall, 6),
                    "f1": round(_safe_div(2 * precision * recall, precision + recall), 6), "n_selected": len(chosen)})
    return {"status": "ok", "n_rows": len(rows), "operating_points": out}
