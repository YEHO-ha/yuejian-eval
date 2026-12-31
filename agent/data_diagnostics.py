# -*- coding: utf-8 -*-
"""P13-02B: data diagnostics over real JSONL datasets.

The module is read-only.  It wraps the existing audit tools rather than
reimplementing duplicate/contamination/agreement logic, and returns an explicit
``review_queue`` plus an immutable data-version manifest.
"""
from __future__ import annotations

import json
import os

from .contracts import AgentError
from . import data_versions


def _read_jsonl(path):
    if not os.path.isfile(path):
        raise AgentError("dataset not found: %s" % path)
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _exact_duplicate_groups(rows):
    groups = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        rid = row.get("id")
        if rid is None:
            continue
        groups.setdefault(str(rid), []).append(row)
    return [{"id": rid, "count": len(items)} for rid, items in groups.items() if len(items) > 1]


def _missing_fields(rows):
    fields = ("id", "claim", "evidence", "gold")
    out = {}
    for field in fields:
        ids = [str(r.get("id")) for r in rows if isinstance(r, dict) and not r.get(field)]
        if ids:
            out[field] = ids[:50]
    return out


def _label_conflicts(rows):
    by_text = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        text = str(row.get("claim") or "") + "\n" + str(row.get("evidence") or "")
        label = row.get("gold", row.get("label"))
        by_text.setdefault(text, set()).add(str(label) if label is not None else "<none>")
    import hashlib
    conflicts = [{"text_sha": hashlib.sha256(k.encode("utf-8")).hexdigest()[:16],
                  "labels": sorted(v), "n_labels": len(v)}
                 for k, v in by_text.items() if len(v) > 1]
    return conflicts[:100]


def _review_items(rows, audit, conflicts, provenance, contamination):
    items = []
    for group in _exact_duplicate_groups(rows):
        items.append({"issue_code": "DUPLICATE_ID", "severity": "high",
                      "row_ids": [group["id"]], "evidence": group,
                      "suggested_action": "合并或重新分配 id 后人工复核", "status": "open"})
    missing = _missing_fields(rows)
    for field, ids in missing.items():
        items.append({"issue_code": "MISSING_FIELD", "severity": "high" if field in ("id", "gold") else "medium",
                      "row_ids": ids, "evidence": {"field": field, "n": len(ids)},
                      "suggested_action": "补齐字段或从评测集排除", "status": "open"})
    for conflict in conflicts:
        items.append({"issue_code": "LABEL_CONFLICT", "severity": "high",
                      "row_ids": [], "evidence": conflict,
                      "suggested_action": "人工确认 gold 标签，保留原始记录", "status": "open"})
    for item in (audit.get("conflict_items") or []):
        items.append({"issue_code": "CONFLICT_SIGNAL", "severity": "medium",
                      "row_ids": [item.get("id")], "evidence": item,
                      "suggested_action": "抽查 claim/evidence 是否自相矛盾", "status": "open"})
    if contamination.get("status") == "COMPUTED":
        for name, report in (contamination.get("sets") or {}).items():
            flags = report.get("flags") or {}
            if flags.get("exact_claim", 0) or flags.get("near_claim", 0):
                items.append({"issue_code": "TRAIN_EVAL_CONTAMINATION", "severity": "high",
                              "row_ids": [], "evidence": {"set": name, "flags": flags},
                              "suggested_action": "从 eval 移除污染样本或从 train 剔除", "status": "open"})
    if provenance.get("status") == "COMPUTED":
        for name, report in (provenance.get("sets") or {}).items():
            if report.get("missing_source") or report.get("source_in_train"):
                items.append({"issue_code": "PROVENANCE_MISSING", "severity": "medium",
                              "row_ids": [], "evidence": {"set": name, "report": report},
                              "suggested_action": "补充来源/split 记录，禁止跨域复用", "status": "open"})
    return items


def _canonical_rows(rows, claim_field=None, evidence_field=None, label_field=None):
    sample = next((r for r in rows if isinstance(r, dict)), {})
    claim_field = claim_field or ("claim" if "claim" in sample else
                                  ("text" if "text" in sample else ("answer" if "answer" in sample else "claim")))
    evidence_field = evidence_field or ("evidence" if "evidence" in sample else
                                        ("context" if "context" in sample else "evidence"))
    label_field = label_field or ("gold" if "gold" in sample else ("label" if "label" in sample else "gold"))
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        item = dict(row)
        item["claim"] = row.get(claim_field, row.get("claim", ""))
        item["evidence"] = row.get(evidence_field, row.get("evidence", ""))
        label_value = row.get(label_field, row.get("gold"))
        item["gold"] = str(label_value) if label_value is not None else None
        item["label"] = item["gold"]
        out.append(item)
    return out, {"claim": claim_field, "evidence": evidence_field, "label": label_field}


def diagnose_dataset(dataset_path, train_path=None, version_root=None,
                     text_field="evidence", near_threshold=0.9,
                     claim_field=None, evidence_field=None, label_field=None):
    raw_rows = _read_jsonl(dataset_path)
    rows, field_map = _canonical_rows(raw_rows, claim_field, evidence_field, label_field)
    from ._tooling import tool_module
    audit_data = tool_module("audit_data")
    audit, conflict_report = audit_data.audit, audit_data.conflict_report
    audit_result = audit(rows, text_field=text_field, neardup_threshold=near_threshold)
    conflict = conflict_report(rows, text_field=text_field)
    audit_result["conflict_items"] = conflict.get("items") or []
    conflicts = _label_conflicts(rows)

    contamination = {"status": "NOT_PROVIDED"}
    provenance = {"status": "NOT_PROVIDED"}
    if train_path:
        train_rows = _read_jsonl(train_path)
        from ._tooling import tool_module
        contamination_audit = tool_module("contamination_audit").audit
        provenance_audit = tool_module("split_provenance_audit").audit
        contamination = {"status": "COMPUTED",
                         "result": contamination_audit(train_rows, [("eval", rows)])}
        contamination["sets"] = contamination["result"].get("sets") or {}
        provenance = {"status": "COMPUTED",
                      "result": provenance_audit([("eval", rows)], train_rows)}

    review_items = _review_items(rows, audit_result, conflicts, provenance, contamination)
    manifest = None
    if version_root:
        current = data_versions.create_version(dataset_path, version_root)
        manifest = current
    return {
        "schema": "yuejian.data_diagnostics.v1",
        "status": "COMPLETED",
        "dataset": os.path.abspath(dataset_path),
        "dataset_sha256": data_versions.dataset_fingerprint(dataset_path),
        "n_rows": len(rows),
        "field_map": field_map,
        "audit": audit_result,
        "label_conflicts": conflicts,
        "contamination": contamination,
        "provenance": provenance,
        "review_queue": {"schema": "yuejian.review_queue.v1", "n": len(review_items),
                         "items": review_items[:200], "status": "open"},
        "data_version": manifest,
        "limitations": ["duplicate/contamination heuristics are shortlists, not labels",
                        "no dataset row was modified"],
    }


def export_review_queue(result, path):
    items = (result.get("review_queue") or {}).get("items") or []
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for item in items:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return os.path.abspath(path)
