# -*- coding: utf-8 -*-
"""P15 evaluation alignment and denominator guards.

Imported prediction files are joined to datasets by a stable row identity.  A
duplicate id is never collapsed into a dict: the caller gets an explicit
alignment status and the pairing result is marked untrustworthy instead of
silently producing a "clean" accuracy.
"""
from __future__ import annotations

from collections import Counter, defaultdict


def _value(row, field):
    if not field:
        return None
    if isinstance(row, dict):
        if field in row:
            return row.get(field)
        if "." in str(field):
            cur = row
            for part in str(field).split("."):
                if not isinstance(cur, dict):
                    return None
                cur = cur.get(part)
            return cur
    return None


def stable_rows(rows, id_field="id"):
    """Return rows with an explicit stable identity.

    ``row_index`` is always present.  ``row_key`` is unique even when the
    original id is duplicated; ``occurrence`` counts duplicate occurrences.
    """
    seen = Counter()
    out = []
    for index, row in enumerate(rows or []):
        item = dict(row) if isinstance(row, dict) else {"value": row}
        original = _value(item, id_field)
        has_id = original is not None and str(original) != ""
        explicit_key = _value(item, "row_key")
        explicit_index = _value(item, "row_index")
        identity_explicit = explicit_key is not None or explicit_index is not None
        if has_id:
            key = str(original)
            occurrence = seen[key]
            seen[key] += 1
            row_key = key if occurrence == 0 else "%s#%d" % (key, occurrence)
        else:
            key = None
            occurrence = 0
            row_key = "row:%d" % index
        item["_row_index"] = index
        item["_original_id"] = original
        item["_row_key"] = row_key
        item["_occurrence"] = occurrence
        item["_identity_explicit"] = identity_explicit
        item["_input_row_key"] = explicit_key
        item["_input_row_index"] = explicit_index
        out.append(item)
    return out


def _explicit_key(row):
    if not row.get("_identity_explicit"):
        return None
    value = row.get("_input_row_key")
    if value is not None and str(value) != "":
        return str(value)
    return None


def _explicit_index(row):
    if not row.get("_identity_explicit"):
        return None
    value = row.get("_input_row_index")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def align_predictions(dataset_rows, prediction_rows, id_field="id", prediction_id_field="id"):
    """Align predictions to every dataset row and report all failure buckets.

    Duplicate ids on either side are *not* paired by dictionary overwrite.  If a
    prediction row carries ``row_index`` or ``row_key`` we can use that explicit
    identity; otherwise the duplicate group is marked ambiguous and pairing is
    suppressed.
    """
    ds_rows = stable_rows(dataset_rows, id_field=id_field)
    pred_rows = stable_rows(prediction_rows, id_field=prediction_id_field)

    ds_by_id = defaultdict(list)
    ds_by_key = {}
    for row in ds_rows:
        ds_by_key[row["_row_key"]] = row
        original = row.get("_original_id")
        if original is not None and str(original) != "":
            ds_by_id[str(original)].append(row)

    ds_dup_ids = {key: len(items) for key, items in ds_by_id.items() if len(items) > 1}
    pred_groups = defaultdict(list)
    for row in pred_rows:
        original = row.get("_original_id")
        if original is not None and str(original) != "":
            pred_groups[str(original)].append(row)
    pred_dup_ids = {key: len(items) for key, items in pred_groups.items() if len(items) > 1}

    matched = []
    missing = []
    ambiguous = []
    used_keys = set()
    used_pred = set()

    # Explicit row identity is safest and resolves duplicate-id files.
    for pred in pred_rows:
        key = _explicit_key(pred)
        if key and key in ds_by_key and key not in used_keys:
            ds = ds_by_key[key]
            matched.append((ds, pred, "explicit_row_key"))
            used_keys.add(key)
            used_pred.add(id(pred))
            continue
        index = _explicit_index(pred)
        if index is not None and 0 <= index < len(ds_rows):
            ds = ds_rows[index]
            if ds["_row_key"] not in used_keys:
                matched.append((ds, pred, "explicit_row_index"))
                used_keys.add(ds["_row_key"])
                used_pred.add(id(pred))

    # Unique ids can be joined directly.
    for pred in pred_rows:
        if id(pred) in used_pred:
            continue
        original = pred.get("_original_id")
        if original is None or str(original) == "":
            continue
        key = str(original)
        items = ds_by_id.get(key) or []
        if len(items) == 1 and key not in ds_dup_ids:
            ds = items[0]
            if ds["_row_key"] in used_keys:
                continue
            matched.append((ds, pred, "id"))
            used_keys.add(ds["_row_key"])
            used_pred.add(id(pred))
        elif len(items) > 1:
            # Every row in the duplicate group is ambiguous without an explicit
            # row identity; do not quietly choose the first one.
            for ds in items:
                if ds["_row_key"] not in used_keys:
                    ambiguous.append((ds, pred, "duplicate_id_without_row_identity"))
                    used_keys.add(ds["_row_key"])
            used_pred.add(id(pred))

    for ds in ds_rows:
        if ds["_row_key"] not in used_keys:
            missing.append(ds)

    extra = [pred for pred in pred_rows if id(pred) not in used_pred]

    alignment_status = "OK"
    if ds_dup_ids or pred_dup_ids:
        alignment_status = "DUPLICATE_ID_AMBIGUOUS" if ambiguous else "DUPLICATE_ID_EXPLICIT_KEY"
    if not ds_rows:
        alignment_status = "EMPTY_DATASET"

    rows = []
    match_by_ds = {ds["_row_key"]: (ds, pred, method) for ds, pred, method in matched}
    for ds in ds_rows:
        pair = match_by_ds.get(ds["_row_key"])
        if pair:
            _, pred, method = pair
            item = dict(ds)
            item["prediction_row"] = pred
            item["alignment_method"] = method
            item["prediction_status"] = "matched"
        else:
            item = dict(ds)
            item["prediction_row"] = None
            item["alignment_method"] = None
            item["prediction_status"] = "ambiguous" if any(
                ds["_row_key"] == x[0]["_row_key"] for x in ambiguous) else "missing"
        rows.append(item)

    return {
        "schema": "yuejian.eval_alignment.v1",
        "dataset_total_rows": len(ds_rows),
        "dataset_unique_ids": len(ds_by_id),
        "dataset_duplicate_ids": ds_dup_ids,
        "prediction_total_rows": len(pred_rows),
        "prediction_unique_ids": len(pred_groups),
        "prediction_duplicate_ids": pred_dup_ids,
        "matched_rows": len(matched),
        "missing_prediction_rows": len(missing),
        "ambiguous_rows": len(ambiguous),
        "extra_prediction_rows": len(extra),
        "missing_row_keys": [x["_row_key"] for x in missing],
        "ambiguous_row_keys": [x[0]["_row_key"] for x in ambiguous],
        "extra_prediction_keys": [x["_row_key"] for x in extra],
        "alignment_status": alignment_status,
        "trustworthy_pairing": alignment_status == "OK" and not ds_dup_ids and not pred_dup_ids,
        "rows": rows,
    }


def _norm_label(value):
    if value is None:
        return None
    text = str(value)
    return text if text != "" else None


def classification_metrics_v3(alignment, labels=None):
    """Compute valid and full-denominator metrics from an alignment object."""
    rows = alignment.get("rows") or []
    total = len(rows)
    allowed = set(str(x) for x in (labels or []) if x is not None)
    gold_values = []
    valid = []
    invalid_gold = []
    invalid_pred = []
    missing = []
    ambiguous = []

    for row in rows:
        gold = _norm_label(row.get("gold", row.get("label", row.get("relation"))))
        pred_row = row.get("prediction_row") or {}
        pred = _norm_label(pred_row.get("prediction", pred_row.get("pred", pred_row.get("label"))))
        if pred is None and pred_row.get("spans"):
            pred = "1"
        status = row.get("prediction_status")
        if status == "missing":
            missing.append(row)
        elif status == "ambiguous":
            ambiguous.append(row)
        if gold is not None:
            gold_values.append(gold)
        if gold is None:
            invalid_gold.append(row)
            continue
        if allowed and gold not in allowed:
            # A label outside the declared task label space is invalid gold, not
            # a valid row that silently inflates accuracy/coverage.
            invalid_gold.append(row)
            continue
        if pred is None or status != "matched":
            # Missing/ambiguous predictions are wrong in the full denominator
            # but are not eligible for the "valid only" metric.
            continue
        if allowed and pred not in allowed:
            invalid_pred.append(row)
            continue
        valid.append((gold, pred))

    def _macro(pairs):
        if not pairs:
            return None, {}
        labels_present = sorted({g for g, _ in pairs})
        per = {}
        for label in labels_present:
            tp = sum(1 for g, p in pairs if g == label and p == label)
            fp = sum(1 for g, p in pairs if g != label and p == label)
            fn = sum(1 for g, p in pairs if g == label and p != label)
            precision = tp / float(tp + fp) if tp + fp else 0.0
            recall = tp / float(tp + fn) if tp + fn else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            per[label] = {
                "precision": round(precision, 6), "recall": round(recall, 6),
                "f1": round(f1, 6), "support": sum(1 for g, _ in pairs if g == label),
            }
        return round(sum(v["f1"] for v in per.values()) / len(per), 6), per

    macro_valid, per_class = _macro(valid)
    correct_valid = sum(1 for g, p in valid if g == p)
    correct_full = correct_valid
    full_pairs = list(valid)
    # Full denominator: every dataset row contributes; missing/ambiguous/invalid
    # predictions and missing gold are treated as wrong.
    full_denominator = max(total, 0)
    accuracy_valid = round(correct_valid / float(len(valid)), 6) if valid else None
    accuracy_full = round(correct_full / float(full_denominator), 6) if full_denominator else None

    return {
        "kind": "classification",
        "metrics_version": "3.0",
        "total": total,
        "dataset_total_rows": total,
        "valid_scored_rows": len(valid),
        "coverage": round(len(valid) / float(total), 6) if total else 0.0,
        "accuracy": accuracy_valid,
        "accuracy_valid": accuracy_valid,
        "accuracy_scored": accuracy_valid,
        "accuracy_full_as_wrong": accuracy_full,
        "macro_f1": macro_valid,
        "macro_f1_valid": macro_valid,
        "macro_f1_full_as_wrong": _macro(full_pairs)[0],
        "per_class": per_class,
        "missing_predictions": len(missing),
        "missing_prediction_rows": len(missing),
        "ambiguous_predictions": len(ambiguous),
        "invalid_gold": len(invalid_gold),
        "invalid_pred": len(invalid_pred),
        "invalid_gold_rows": len(invalid_gold),
        "invalid_prediction_rows": len(invalid_pred),
        "label_space": sorted(set(gold_values)),
        "alignment_status": alignment.get("alignment_status"),
        "trustworthy_pairing": bool(alignment.get("trustworthy_pairing")),
        "duplicate_dataset_ids": alignment.get("dataset_duplicate_ids") or {},
        "duplicate_prediction_ids": alignment.get("prediction_duplicate_ids") or {},
        "missing_row_keys": alignment.get("missing_row_keys") or [],
        "ambiguous_row_keys": alignment.get("ambiguous_row_keys") or [],
    }
