# -*- coding: utf-8 -*-
"""RC7 Studio helpers: data validation, quality report, mapping confidence, Span CSV, per-row span stats.

All metrics come from the SAME engine used by CLI/Studio (span_backend.char_span_prf). Nothing here
re-implements evaluation; this module only inspects inputs and serialises existing results.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json

LABELS = ("supports", "refutes", "insufficient")

# canonical field -> alias names (ordered; earlier = stronger)
FIELD_ALIASES = {
    "id": ["id", "sample_id", "sid", "uid", "qid"],
    "question": ["question", "claim", "query", "text"],
    "answer": ["answer", "text", "claim", "passage", "response"],
    "gold": ["gold", "gold_label", "relation", "label", "reference.relation"],
    "evidence": ["evidence", "evidence_text", "context", "passages"],
    "lang": ["lang", "language"],
    "group": ["group_id", "group", "source"],
    "gold_spans": ["gold_spans", "spans_gold", "gold_span", "spans"],
    "pred": ["pred", "prediction", "relation", "label", "pred_label"],
    "status": ["status"],
}


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _cols(rows):
    keys = []
    for r in rows[:50]:
        if isinstance(r, dict):
            for k in r.keys():
                if k not in keys:
                    keys.append(k)
    return keys


def _pick(row, key):
    if not key:
        return None
    cur = row
    for part in str(key).split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def mapping_detail(sample_cols, pred_cols):
    """Return per-target {column, confidence, reason} for auto-detected mapping."""
    out = {}
    sc = list(sample_cols)
    pc = list(pred_cols) if pred_cols else list(sample_cols)
    for target, aliases in FIELD_ALIASES.items():
        pool = pc if target in ("pred", "status") else sc
        chosen, conf, reason = "", 0.0, "未找到匹配字段，使用空值"
        for rank, name in enumerate(aliases):
            if name in pool:
                chosen = name
                if rank == 0:
                    conf, reason = 1.0, "字段名精确匹配 '%s'" % name
                else:
                    conf, reason = 0.85, "别名匹配 '%s'（同义字段）" % name
                break
        if not chosen and pool:
            chosen = pool[0]
            conf, reason = 0.4, "无明确字段，回退首列 '%s'（需人工确认）" % chosen
        out[target] = {"column": chosen, "confidence": conf, "reason": reason}
    return out


def _span_len(text):
    return len(text or "")


def _as_spans(value):
    if value is None or value == "":
        return None
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        try:
            value = json.loads(s)
        except ValueError:
            return "INVALID"
    if isinstance(value, list):
        return value
    return "INVALID"


def _span_valid(sp, text_len):
    try:
        if isinstance(sp, (list, tuple)) and len(sp) >= 2:
            a, b = int(sp[0]), int(sp[1])
        elif isinstance(sp, dict):
            a, b = int(sp.get("start")), int(sp.get("end"))
        else:
            return False, "span 不是 [start,end] 或 {start,end}"
        if a < 0 or b < a or b > text_len:
            return False, "坐标越界或逆序（0<=start<=end<=%d）" % text_len
        return True, ""
    except (TypeError, ValueError):
        return False, "坐标不是整数"


def validate(sample_rows, pred_rows, task, mapping=None):
    """Row-level validation. Never mutates input. Returns {ok, errors, quality, mapping}."""
    errors = []
    quality = {"samples_rows": len(sample_rows), "preds_rows": len(pred_rows or []),
               "columns": _cols(sample_rows), "pred_columns": _cols(pred_rows or [])}

    def err(file, row, field, code, message, fix):
        errors.append({"file": file, "row": row, "field": field, "code": code,
                       "message": message, "fix": fix})

    if not sample_rows:
        err("samples", 0, "", "empty", "样本文件为空或无法解析", "请上传非空 JSONL/CSV")
        return {"ok": False, "errors": errors, "quality": quality, "mapping": mapping or {}}

    sid_col = ((mapping or {}).get("samples") or {}).get("s_id") or "id"
    gold_col = ((mapping or {}).get("samples") or {}).get("s_gold") or "gold"
    answer_col = ((mapping or {}).get("samples") or {}).get("s_answer") or "answer"
    pid_col = ((mapping or {}).get("preds") or {}).get("p_id") or "id"
    pred_col = ((mapping or {}).get("preds") or {}).get("p_label") or "pred"

    # missing required columns
    scols = set(_cols(sample_rows))
    if str(sid_col).split(".")[0] not in scols:
        err("samples", 0, sid_col, "missing_column", "样本缺少 id 字段", "选择一列作为 sample id")
    if task == "span":
        if "gold_spans" not in scols:
            err("samples", 0, "gold_spans", "missing_column", "Span 任务缺少 gold_spans", "提供 gold_spans（[[start,end],...]）")
    else:
        if str(gold_col).split(".")[0] not in scols:
            err("samples", 0, gold_col, "missing_column", "分类任务缺少 gold 标签字段", "选择一列作为 gold 标签")
        if pred_rows:
            pcols = set(_cols(pred_rows))
            if str(pid_col).split(".")[0] not in pcols:
                err("preds", 0, pid_col, "missing_column", "预测缺少 id 字段", "选择一列作为预测 id")
            if str(pred_col).split(".")[0] not in pcols:
                err("preds", 0, pred_col, "missing_column", "预测缺少标签字段", "选择一列作为预测标签")

    # duplicates + required values + label legality
    seen = {}
    label_dist = {}
    null_rate = {c: 0 for c in quality["columns"]}
    for i, row in enumerate(sample_rows, 1):
        for c in quality["columns"]:
            if _pick(row, c) in (None, ""):
                null_rate[c] += 1
        sid = _pick(row, sid_col)
        if sid in (None, ""):
            err("samples", i, sid_col, "missing_id", "id 为空", "补全或删除该行")
        else:
            key = str(sid)
            if key in seen:
                err("samples", i, sid_col, "duplicate_id", "id '%s' 与第 %d 行重复" % (key, seen[key]),
                    "保证 id 唯一")
            seen[key] = i
        if task == "span":
            ans = _pick(row, answer_col)
            text_len = _span_len(str(ans) if ans is not None else "")
            spans = _as_spans(_pick(row, "gold_spans"))
            if spans == "INVALID":
                err("samples", i, "gold_spans", "span_type", "gold_spans 不是合法 JSON 数组", "改为 [[start,end],...]")
            elif isinstance(spans, list):
                for sp in spans:
                    ok, why = _span_valid(sp, text_len)
                    if not ok:
                        err("samples", i, "gold_spans", "span_range", "gold span 非法：%s" % why,
                            "按 Unicode codepoint 半开区间修正")
                    elif isinstance(sp, dict) and sp.get("text") is not None:
                        a, b = int(sp["start"]), int(sp["end"])
                        if str(ans)[a:b] != str(sp["text"]):
                            err("samples", i, "gold_spans", "span_text_mismatch",
                                "span.text 与原文切片不一致", "确保 text==answer[start:end]")
        else:
            gold = _pick(row, gold_col)
            if isinstance(gold, dict):
                gold = gold.get("relation")
            if gold not in (None, ""):
                label_dist[str(gold)] = label_dist.get(str(gold), 0) + 1
                if str(gold) not in LABELS:
                    err("samples", i, gold_col, "invalid_label", "非法 gold 标签 '%s'" % gold,
                        "只允许 %s" % (LABELS,))
    quality["null_rate"] = {c: round(v / len(sample_rows), 4) for c, v in null_rate.items()}

    if task != "span" and pred_rows:
        pred_dist = {}
        psee = set()
        for i, row in enumerate(pred_rows, 1):
            pid = _pick(row, pid_col)
            if pid in (None, ""):
                err("preds", i, pid_col, "missing_id", "预测 id 为空", "补全或删除该行")
                continue
            key = str(pid)
            if key in psee:
                err("preds", i, pid_col, "duplicate_id", "预测 id '%s' 重复" % key, "预测 id 必须唯一")
            psee.add(key)
            if key not in seen:
                err("preds", i, pid_col, "id_not_in_samples", "预测 id '%s' 不在样本中" % key, "对齐样本 id")
            status = _pick(row, ((mapping or {}).get("preds") or {}).get("p_status") or "status") or "completed"
            lab = _pick(row, pred_col)
            if str(status) == "completed":
                if lab in (None, ""):
                    err("preds", i, pred_col, "missing_pred", "completed 但预测标签为空", "补全标签或改 status")
                else:
                    pred_dist[str(lab)] = pred_dist.get(str(lab), 0) + 1
                    if str(lab) not in LABELS:
                        err("preds", i, pred_col, "invalid_label", "非法预测标签 '%s'" % lab,
                            "只允许 %s" % (LABELS,))
        missing = [s for s in seen if s not in psee]
        if missing:
            err("preds", 0, pid_col, "missing_predictions",
                "有 %d 个样本没有预测行（如 %s）" % (len(missing), ", ".join(missing[:3])),
                "补齐预测或接受这些样本按未完成统计")
        quality["pred_dist"] = pred_dist
    quality["label_dist"] = label_dist
    quality["duplicate_ids"] = sum(1 for e in errors if e["code"] == "duplicate_id")
    quality["error_count"] = len(errors)
    return {"ok": len(errors) == 0, "errors": errors, "quality": quality, "mapping": mapping or {}}


def per_row_span(gold_rows, pred_map):
    """Per-sample TP/FP/FN using the shared engine on one row at a time (identical metric code)."""
    try:
        from span_backend import char_span_prf
    except ImportError:
        from tools.span_backend import char_span_prf
    out = {}
    for g in gold_rows:
        gid = str(g.get("id"))
        one_pred = {gid: pred_map.get(gid, {})} if gid in pred_map else {}
        m = char_span_prf([g], one_pred)
        gold_spans = g.get("gold_spans")
        if gold_spans is None:
            gstatus = "gold_unknown"
        elif isinstance(gold_spans, list) and len(gold_spans) == 0:
            gstatus = "clean"
        else:
            gstatus = "gold_present"
        out[gid] = {"tp": m.get("char_tp", 0), "fp": m.get("char_fp", 0), "fn": m.get("char_fn", 0),
                    "status": (pred_map.get(gid) or {}).get("status", "unknown"),
                    "gold_status": gstatus}
    return out


def _fmt(v):
    if v is None:
        return "N/A"
    try:
        return "%.6f" % float(v)
    except (TypeError, ValueError):
        return str(v)


def span_csv_summary(metrics):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    cols = ["n_rows", "char_tp", "char_fp", "char_fn", "precision", "recall", "f1",
            "clean_false_alarm_rate", "unknown", "failed", "partial", "coordinate"]
    w.writerow(cols)
    w.writerow([metrics.get(k) if k != "coordinate" else "Unicode codepoint half-open [start,end)"
                for k in cols])
    return buf.getvalue()


def span_csv_details(gold_rows, pred_map, per_row=None):
    per_row = per_row or per_row_span(gold_rows, pred_map)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["sample_id", "answer", "gold_spans", "pred_spans", "tp", "fp", "fn",
                "precision", "recall", "f1", "gold_status", "pred_status", "error_type",
                "coordinate"])
    for g in gold_rows:
        gid = str(g.get("id"))
        r = per_row.get(gid, {})
        tp, fp, fn = r.get("tp", 0), r.get("fp", 0), r.get("fn", 0)
        prec = tp / (tp + fp) if (tp + fp) else None
        rec = tp / (tp + fn) if (tp + fn) else None
        f1 = (2 * prec * rec / (prec + rec)) if (prec and rec) else (0.0 if (prec is not None or rec is not None) else None)
        pred = pred_map.get(gid) or {}
        gold_status = r.get("gold_status", "")
        pred_status = r.get("status", "unknown")
        if pred_status == "failed":
            etype = "failed"
        elif gold_status == "gold_unknown":
            etype = "gold_unknown"
        elif gold_status == "clean":
            etype = "clean_false_alarm" if fp > 0 else "clean_ok"
        elif tp == 0 and fp > 0 and fn > 0:
            etype = "FP+FN"
        elif fp > 0:
            etype = "FP"
        elif fn > 0:
            etype = "FN"
        else:
            etype = "TP"
        w.writerow([gid, g.get("answer", ""),
                    json.dumps(g.get("gold_spans"), ensure_ascii=False),
                    json.dumps(pred.get("spans"), ensure_ascii=False),
                    tp, fp, fn, _fmt(prec), _fmt(rec), _fmt(f1),
                    gold_status, pred_status, etype, "codepoint [start,end)"])
    return buf.getvalue()


def _span_list(v):
    if v in (None, "", []):
        return []
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except Exception:
            return [str(v)]
    out = []
    for x in v or []:
        if isinstance(x, dict):
            s = x.get("start", x.get("s"))
            e = x.get("end", x.get("e"))
        elif isinstance(x, (list, tuple)) and len(x) >= 2:
            s, e = x[0], x[1]
        else:
            continue
        try:
            out.append([int(s), int(e)])
        except Exception:
            continue
    return sorted(out)


def _pick_id_field(rows):
    if not rows:
        raise ValueError("empty dataset")
    best = None
    for cand in ("id", "sample_id", "qid", "uid"):
        if all(cand in r and str(r.get(cand) or "").strip() for r in rows):
            best = cand
            break
    if not best:
        raise ValueError("no stable sample id field found (need id/sample_id/qid)")
    return best


def dataset_diff(old_rows, new_rows):
    """Field-level diff aligned by sample id. Missing field is distinct from empty string."""
    if not old_rows or not new_rows:
        raise ValueError("both datasets need at least one row")
    f_old, f_new = _pick_id_field(old_rows), _pick_id_field(new_rows)
    def index(rows, field, label):
        out = {}
        for i, r in enumerate(rows):
            sid = str(r.get(field) or "").strip()
            if not sid:
                raise ValueError("%s row %d has empty id" % (label, i + 1))
            if sid in out:
                raise ValueError("%s has duplicate id %r" % (label, sid))
            out[sid] = r
        return out
    A, B = index(old_rows, f_old, "old"), index(new_rows, f_new, "new")
    added = [{"id": k, "row": B[k]} for k in B if k not in A]
    deleted = [{"id": k, "row": A[k]} for k in A if k not in B]
    modified, unchanged = [], []
    span_fields = ("gold_spans", "spans", "pred_spans")
    for sid in [k for k in B if k in A]:
        a, b = A[sid], B[sid]
        fields = []
        for key in sorted(set(a) | set(b), key=str):
            if key == f_old or key == f_new:
                continue
            in_a, in_b = key in a, key in b
            if not in_a or not in_b:
                fields.append({"field": key, "kind": "added" if in_b else "removed",
                               "old": a.get(key), "new": b.get(key)})
                continue
            if key in span_fields:
                va, vb = a.get(key), b.get(key)
                # None (unknown) is distinct from [] (known empty), even for span fields.
                if (va is None) != (vb is None) or _span_list(va) != _span_list(vb):
                    fields.append({"field": key, "kind": "span_changed",
                                   "old": _span_list(va) if va is not None else None,
                                   "new": _span_list(vb) if vb is not None else None})
            else:
                if a.get(key) != b.get(key):
                    fields.append({"field": key, "kind": "changed", "old": a.get(key), "new": b.get(key)})
        if fields:
            modified.append({"id": sid, "fields": fields})
        else:
            unchanged.append(sid)
    return {"ok": True, "id_field": f_old, "old_count": len(A), "new_count": len(B),
            "added": added, "deleted": deleted, "modified": modified,
            "unchanged": {"count": len(unchanged), "ids": unchanged[:200]},
            "summary": {"added": len(added), "deleted": len(deleted),
                        "modified": len(modified), "unchanged": len(unchanged)}}
