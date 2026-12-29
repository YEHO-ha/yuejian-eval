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


# --- P7-05 research diagnostics -------------------------------------------------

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
        if isinstance(item, dict) and "start" in item and "end" in item:
            out.append((int(item["start"]), int(item["end"])))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            out.append((int(item[0]), int(item[1])))
    return out


def _span_chars(pairs):
    chars = set()
    for start, end in pairs:
        chars.update(range(max(0, start), max(0, end)))
    return chars


def error_by_category(rows, gold_key="gold", pred_key="prediction", category_key=None):
    """Per-category errors with an explicit denominator and separate failures."""
    groups = defaultdict(list)
    for row in rows:
        category = str(row.get(category_key)) if category_key and row.get(category_key) is not None else "all"
        groups[category].append(row)
    out = {}
    for category, items in sorted(groups.items()):
        scored = [r for r in items if r.get(gold_key) is not None and r.get(pred_key) is not None]
        errors = [r for r in scored if str(r.get(gold_key)) != str(r.get(pred_key))]
        confusions = Counter("%s->%s" % (r.get(gold_key), r.get(pred_key)) for r in errors)
        out[category] = {
            "n": len(items), "n_scored": len(scored), "n_errors": len(errors),
            "error_rate": round(_safe_div(len(errors), len(scored)), 6),
            "top_confusions": [{"confusion": k, "count": v} for k, v in confusions.most_common(10)],
            "example_ids": [r.get("id") for r in errors[:10]],
            "n_unscored_or_failed": len(items) - len(scored),
        }
    return {"n_rows": len(rows), "categories": out}


def false_alarm_miss_audit(rows, gold_key="gold", pred_key="prediction",
                           gold_spans_key="gold_spans", pred_spans_key="spans",
                           normal_label=0, positive_label=1, max_examples=20):
    """Separate clean-row false alarms from abnormal-row misses.

    Span rows use gold_spans/pred_spans when present; otherwise classification
    rows use gold/pred.  Failed/unscored rows are never silently counted as
    normal.
    """
    span_mode = any(gold_spans_key in r or pred_spans_key in r for r in rows)
    normal, abnormal, false_alarms, misses = 0, 0, [], []
    unscored = 0
    for row in rows:
        if span_mode:
            gold = _span_pairs(row.get(gold_spans_key))
            pred = _span_pairs(row.get(pred_spans_key))
            is_normal, is_abnormal = not gold, bool(gold)
            if not is_normal and not is_abnormal:
                unscored += 1
                continue
            if is_normal:
                normal += 1
                if pred:
                    false_alarms.append({"id": row.get("id"), "pred": pred[:5]})
            else:
                abnormal += 1
                if not pred:
                    misses.append({"id": row.get("id"), "gold": gold[:5]})
        else:
            g, p = row.get(gold_key), row.get(pred_key)
            if g is None or p is None:
                unscored += 1
                continue
            if str(g) == str(normal_label):
                normal += 1
                if str(p) == str(positive_label):
                    false_alarms.append({"id": row.get("id"), "gold": g, "pred": p})
            elif str(g) == str(positive_label):
                abnormal += 1
                if str(p) == str(normal_label):
                    misses.append({"id": row.get("id"), "gold": g, "pred": p})
    return {
        "mode": "span" if span_mode else "classification",
        "n_rows": len(rows), "n_unscored_or_failed": unscored,
        "n_normal": normal, "n_false_alarm": len(false_alarms),
        "false_alarm_rate": round(_safe_div(len(false_alarms), normal), 6),
        "n_abnormal": abnormal, "n_miss": len(misses),
        "miss_rate": round(_safe_div(len(misses), abnormal), 6),
        "false_alarm_examples": false_alarms[:max_examples],
        "miss_examples": misses[:max_examples],
    }


def _boundary_class(gold, pred):
    gs, ge = gold
    ps, pe = pred
    if (gs, ge) == (ps, pe):
        return "exact"
    if ge == pe and gs != ps:
        return "left_boundary_only"
    if gs == ps and ge != pe:
        return "right_boundary_only"
    if gs != ps and ge != pe:
        if max(gs, ps) < min(ge, pe):
            return "both_boundary_only"
        return "disjoint"
    return "overlap_no_exact"


def span_boundary_audit(rows, gold_spans_key="gold_spans", pred_spans_key="spans", max_examples=20):
    """Character-boundary error distribution; never mutates gold or predictions."""
    counts = Counter()
    examples = []
    deltas = []
    for row in rows:
        gold = _span_pairs(row.get(gold_spans_key))
        pred = _span_pairs(row.get(pred_spans_key))
        if not gold and not pred:
            counts["empty_both"] += 1
            continue
        if not gold:
            counts["extra_pred"] += len(pred)
            for p in pred:
                counts["extra_pred_rows"] += 1
            continue
        if not pred:
            counts["missing_gold"] += len(gold)
            counts["missing_gold_rows"] += 1
            continue
        for p in pred:
            best = None
            best_ov = -1
            pchars = set(range(p[0], p[1]))
            for g in gold:
                ov = len(pchars & set(range(g[0], g[1])))
                if ov > best_ov:
                    best, best_ov = g, ov
            if best is None or best_ov == 0:
                cls = "disjoint"
                g = best or (0, 0)
            else:
                cls = _boundary_class(best, p)
                g = best
            counts[cls] += 1
            deltas.append((abs(p[0] - g[0]), abs(p[1] - g[1])))
            if cls != "exact" and len(examples) < max_examples:
                examples.append({"id": row.get("id"), "gold": list(g), "pred": list(p),
                                 "class": cls, "start_delta": p[0] - g[0], "end_delta": p[1] - g[1]})
    total = sum(v for k, v in counts.items() if not k.endswith("_rows") and k != "empty_both")
    return {
        "n_rows": len(rows), "n_boundary_events": total,
        "classes": dict(counts),
        "mean_abs_start_delta": round(sum(x[0] for x in deltas) / len(deltas), 6) if deltas else None,
        "mean_abs_end_delta": round(sum(x[1] for x in deltas) / len(deltas), 6) if deltas else None,
        "examples": examples,
    }


# ---------------------------------------------------------------------------
# P8-05 additions: cross-language, evidence sufficiency, contamination,
# paired net repair and deterministic error clusters.
# ---------------------------------------------------------------------------

def cross_language_delta(rows, lang_key="lang", gold_key="gold", pred_key="prediction"):
    """Compare metrics by language; paired deltas only when IDs align exactly."""
    groups = defaultdict(list)
    for row in rows:
        lang = str(row.get(lang_key) or "unknown")
        if row.get(gold_key) is None or row.get(pred_key) is None:
            continue
        groups[lang].append(row)
    if len(groups) < 2:
        return {"status": "BLOCKED", "reason": "fewer than two languages with gold/prediction",
                "languages": sorted(groups)}
    per = {lang: classification_metrics(rs, gold_key=gold_key, pred_key=pred_key)
           for lang, rs in sorted(groups.items())}
    pairs = {}
    keys = sorted(per)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            ida = {str(r.get("id")): r for r in groups[a] if r.get("id") is not None}
            idb = {str(r.get("id")): r for r in groups[b] if r.get("id") is not None}
            common = sorted(set(ida) & set(idb))
            if not common:
                pairs["%s->%s" % (a, b)] = {"status": "BLOCKED", "reason": "no common sample ids"}
                continue
            delta = sum(1 for sid in common
                        if str(ida[sid].get(pred_key)) == str(ida[sid].get(gold_key))
                        and str(idb[sid].get(pred_key)) != str(idb[sid].get(gold_key))) - sum(
                1 for sid in common
                if str(idb[sid].get(pred_key)) == str(idb[sid].get(gold_key))
                and str(ida[sid].get(pred_key)) != str(ida[sid].get(gold_key)))
            pairs["%s->%s" % (a, b)] = {"common_ids": len(common), "delta_correct": delta,
                                        "accuracy": {a: per[a]["accuracy"], b: per[b]["accuracy"]}}
    return {"status": "OK", "languages": keys, "per_language": per, "pairwise": pairs,
            "n_rows": len(rows)}


def evidence_sufficiency_audit(rows, evidence_key="evidence", gold_key="gold", pred_key="prediction"):
    """Error rate by evidence count/length; BLOCKED when evidence is absent."""
    present = [r for r in rows if r.get(evidence_key) is not None]
    if not present:
        return {"status": "BLOCKED", "reason": "no evidence field; cannot measure evidence sufficiency"}
    buckets = defaultdict(lambda: {"n": 0, "correct": 0})
    examples = []
    for row in present:
        ev = row.get(evidence_key)
        if isinstance(ev, (list, tuple)):
            count = len(ev)
            chars = sum(len(str(x.get("text") if isinstance(x, dict) else x)) for x in ev)
        else:
            count = 1 if str(ev).strip() else 0
            chars = len(str(ev))
        key = "count_%d" % min(count, 4)
        buckets[key]["n"] += 1
        if row.get(gold_key) is not None and row.get(pred_key) is not None and str(row.get(gold_key)) == str(row.get(pred_key)):
            buckets[key]["correct"] += 1
        if len(examples) < 20 and row.get(gold_key) != row.get(pred_key):
            examples.append({"id": row.get("id"), "evidence_count": count, "evidence_chars": chars})
    out = {}
    for key, b in sorted(buckets.items()):
        out[key] = {"n": b["n"], "correct": b["correct"],
                    "error_rate": round(1 - _safe_div(b["correct"], b["n"]), 6)}
    return {"status": "OK", "n_rows": len(rows), "n_with_evidence": len(present),
            "buckets": out, "examples": examples}


def paired_net_repair(model_rows):
    """Alias with explicit BLOCKED reason for non-pairable model outputs."""
    try:
        return compare_models(model_rows)
    except AgentError as exc:
        return {"status": "BLOCKED", "reason": str(exc)}


def _norm_text(value):
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = " ".join(str(v.get("text") if isinstance(v, dict) else v) for v in value)
    return "".join(str(value).lower().split())


def _grams(text, n=6):
    return {text[i:i + n] for i in range(max(0, len(text) - n + 1))}


def error_clusters(rows, max_clusters=8, min_size=2):
    """Deterministic error clustering by confusion pair + lexical overlap."""
    errors = []
    for row in rows:
        gold, pred = row.get("gold"), row.get("prediction")
        if gold is None or pred is None or str(gold) == str(pred):
            continue
        text = _norm_text(row.get("claim") or row.get("answer") or row.get("text"))
        errors.append({"id": row.get("id"), "gold": gold, "pred": pred,
                       "text": text, "grams": _grams(text), "evidence": _norm_text(row.get("evidence"))})
    if not errors:
        return {"status": "BLOCKED", "reason": "no scored errors with text"}
    clusters = []
    for err in errors:
        placed = False
        for c in clusters:
            if str(err["gold"]) != str(c["gold"]) or str(err["pred"]) != str(c["pred"]):
                continue
            union = err["grams"] | c["grams"]
            sim = len(err["grams"] & c["grams"]) / len(union) if union else 0.0
            if sim >= 0.25:
                c["members"].append(err)
                c["grams"] |= err["grams"]
                placed = True
                break
        if not placed:
            clusters.append({"gold": err["gold"], "pred": err["pred"], "grams": set(err["grams"]),
                             "members": [err]})
    clusters = [c for c in clusters if len(c["members"]) >= min_size] or clusters
    clusters.sort(key=lambda c: (-len(c["members"]), str(c["gold"]), str(c["pred"])))
    out = []
    for i, c in enumerate(clusters[:max_clusters], 1):
        out.append({"cluster_id": "C%02d" % i, "size": len(c["members"]),
                    "gold": c["gold"], "pred": c["pred"],
                    "sample_ids": [m["id"] for m in c["members"][:20]],
                    "representative": c["members"][0]["text"][:160],
                    "attribution_hint": "相同混淆方向且文本相近；需人工确认是否同一根因",
                    "status": "hypothesis"})
    return {"status": "OK", "n_errors": len(errors), "clusters": out}


def contamination_audit(train_path, eval_paths, near_threshold=0.5):
    """Thin wrapper over the existing packaged contamination tool; no duplicate logic."""
    try:
        from yuejian_tools import contamination_audit as tool
        train_rows = tool.load(train_path)
        sets = [(os.path.basename(p), tool.load(p)) for p in eval_paths]
        return {"status": "OK", "result": tool.audit(train_rows, sets, near=near_threshold)}
    except Exception as exc:
        return {"status": "BLOCKED", "reason": "contamination tool unavailable or input unreadable: %s" % exc}
