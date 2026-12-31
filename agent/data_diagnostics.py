# -*- coding: utf-8 -*-
"""P14 data diagnostics over real datasets.

This module keeps the P13 ``yuejian.data_diagnostics.v1`` envelope and adds the
P14 fields needed by the review workbench: role-aware field mapping, stable
row ids on every finding, exact-content duplicates, bounded near-duplicate
shortlists, version comparison and a persisted review queue.

No dataset row is ever modified.  Heuristic findings are shortlists, not truth
labels; no detection accuracy is claimed without human confirmation.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter, defaultdict

from .contracts import AgentError
from . import data_versions
from . import review_store
from . import p14_workspace


def _read_jsonl(path):
    if not os.path.isfile(path):
        raise AgentError("dataset not found: %s" % path)
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _get(row, field):
    if not field:
        return None
    value = row.get(field)
    if value is not None:
        return value
    if "." in str(field):
        cur = row
        for part in str(field).split("."):
            if not isinstance(cur, dict):
                return None
            cur = cur.get(part)
        return cur
    return None


def _flatten(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, (list, tuple)):
        parts = []
        for item in value:
            if isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("content") or item.get("passage") or item))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    if isinstance(value, dict):
        return str(value.get("text") or value.get("content") or value.get("value") or value)
    return str(value)


def _norm(value):
    return re.sub(r"\s+", "", _flatten(value)).lower()


def _choose(sample, explicit, candidates):
    if explicit:
        return explicit
    for name in candidates:
        if name in sample and sample.get(name) is not None and str(sample.get(name)).strip() != "":
            return name
    return None


def _canonical_rows(rows, claim_field=None, evidence_field=None, label_field=None,
                    answer_field=None, reference_field=None, source_field=None):
    sample = next((r for r in rows if isinstance(r, dict)), {})
    answer_field = _choose(sample, answer_field, ("answer", "response", "output"))
    claim_field = _choose(sample, claim_field, ("claim", "statement", "text"))
    evidence_field = _choose(sample, evidence_field, ("evidence", "context", "documents", "passage"))
    label_field = _choose(sample, label_field, ("gold", "label", "relation", "verdict"))
    reference_field = _choose(sample, reference_field, ("reference", "gold_answer", "reference_answer"))
    source_field = _choose(sample, source_field, ("source", "source_id", "source_family", "group_id", "url"))
    values = {"id": _choose(sample, None, ("id", "uid", "row_id", "sample_id")),
              "answer": answer_field, "claim": claim_field, "evidence": evidence_field,
              "label": label_field, "reference": reference_field, "source": source_field}
    out = []
    seen_ids = Counter()
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        item = dict(row)
        original_id = _get(row, values["id"])
        if original_id is not None and str(original_id) != "":
            base_key = str(original_id)
            occurrence = seen_ids[base_key]
            seen_ids[base_key] += 1
            row_key = base_key if occurrence == 0 else "%s#%d" % (base_key, occurrence)
        else:
            occurrence = 0
            row_key = "row:%d" % idx
        item["_row_key"] = row_key
        item["_row_index"] = idx
        item["_original_id"] = original_id
        # Keep a canonical id field for the lower-level audit tool.  Datasets may
        # use uid/row_id/sample_id; without this copy the governance page reports
        # every row as missing an id even though the field map found one.
        item["id"] = str(original_id) if original_id is not None and str(original_id) != "" else None
        item["_occurrence"] = occurrence
        answer = _flatten(_get(row, answer_field)) if answer_field else _flatten(row.get("answer"))
        claim_value = _flatten(_get(row, claim_field)) if claim_field else ""
        claim_source = claim_field if claim_field else None
        if not claim_value and answer:
            claim_value = answer
            claim_source = "answer_fallback"
        item["answer"] = answer
        item["claim"] = claim_value
        item["_claim_source"] = claim_source
        item["evidence"] = _flatten(_get(row, evidence_field)) if evidence_field else _flatten(row.get("evidence"))
        item["reference"] = _flatten(_get(row, reference_field)) if reference_field else _flatten(row.get("reference"))
        label_value = _get(row, label_field)
        if isinstance(label_value, dict):
            label_value = label_value.get("relation") or label_value.get("label") or label_value.get("value")
        item["gold"] = str(label_value) if label_value is not None else None
        item["label"] = item["gold"]
        if source_field:
            item["source"] = _flatten(_get(row, source_field))
        elif row.get("source") is not None or row.get("source_id") is not None:
            item["source"] = _flatten(row.get("source") or row.get("source_id"))
        item["language"] = str(row.get("language") or row.get("lang") or "unknown")
        out.append(item)
    field_map = {
        "id": values["id"], "answer": answer_field, "claim": claim_field,
        "evidence": evidence_field, "label": label_field, "reference": reference_field,
        "source": source_field,
        "claim_source": "answer_fallback" if any(x.get("_claim_source") == "answer_fallback" for x in out) else claim_field,
    }
    return out, field_map


def _duplicate_id_groups(rows):
    counts = Counter(str(r.get("_row_key")) for r in rows if r.get("_original_id") is not None)
    out = []
    index = defaultdict(list)
    for r in rows:
        if r.get("_original_id") is None:
            continue
        index[str(r.get("_original_id"))].append(r)
    for rid, items in index.items():
        if len(items) > 1:
            out.append({"id": rid, "count": len(items),
                        "row_ids": [x["_row_key"] for x in items],
                        "row_indexes": [x["_row_index"] for x in items],
                        "original_ids": [x.get("_original_id") for x in items]})
    return out


def _content_signature(row):
    text = _norm(row.get("claim")) + "\x00" + _norm(row.get("evidence")) + "\x00" + str(row.get("gold"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _duplicate_content_groups(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[_content_signature(row)].append(row)
    out = []
    for sig, items in groups.items():
        if len(items) > 1:
            out.append({"content_sha": sig[:16], "count": len(items),
                        "row_ids": [x["_row_key"] for x in items],
                        "row_indexes": [x["_row_index"] for x in items],
                        "original_ids": [x.get("_original_id") for x in items]})
    return out


_MERSENNE = (1 << 61) - 1


def _shingles(text, k=3):
    text = _norm(text)
    if not text:
        return set()
    if len(text) <= k:
        return {text}
    return {text[i:i + k] for i in range(len(text) - k + 1)}


def _minhash_signature(shingles, n_hashes=32):
    if not shingles:
        return []
    ordered = sorted(shingles)[:128]
    sig = []
    for seed in range(n_hashes):
        best = None
        for value in ordered:
            h = (seed + 1) * 1315423911 + sum((i + 1) * ord(ch) for i, ch in enumerate(value))
            h = ((h ^ (h >> 13)) * 1274126177) & _MERSENNE
            best = h if best is None or h < best else best
        sig.append(best)
    return sig


def _jaccard(a, b):
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def _minhash_near_groups(rows, threshold=0.9, max_rows=40000, max_pairs=500000):
    """MinHash + LSH candidate generation with exact Jaccard verification."""
    candidates = [r for r in rows if len(_norm(r.get("claim") or r.get("evidence"))) >= 20]
    skipped = max(0, len(candidates) - max_rows)
    candidates = candidates[:max_rows]
    shingle_map = {}
    sigs = []
    for row in candidates:
        text = _norm(row.get("claim")) + "\n" + _norm(row.get("evidence"))[:4000]
        shingles = _shingles(text, 3)
        shingle_map[row["_row_key"]] = shingles
        sigs.append(_minhash_signature(shingles, 64))
    bands = 8
    rows_per_band = 4
    buckets = defaultdict(list)
    for idx, sig in enumerate(sigs):
        if not sig:
            continue
        for band in range(bands):
            start = band * rows_per_band
            key = tuple(sig[start:start + rows_per_band])
            buckets[(band, key)].append(idx)
    pairs = 0
    compared = 0
    matched = []
    seen = set()
    truncated = False
    for bucket in buckets.values():
        if len(bucket) < 2:
            continue
        for i in range(len(bucket)):
            for j in range(i + 1, len(bucket)):
                a_idx, b_idx = bucket[i], bucket[j]
                key = tuple(sorted((a_idx, b_idx)))
                if key in seen:
                    continue
                seen.add(key)
                pairs += 1
                if pairs > max_pairs:
                    truncated = True
                    break
                a, b = candidates[a_idx], candidates[b_idx]
                compared += 1
                sim = _jaccard(shingle_map.get(a["_row_key"], set()), shingle_map.get(b["_row_key"], set()))
                if sim >= threshold:
                    matched.append((a, b, round(sim, 6)))
            if truncated:
                break
        if truncated:
            break
    # connected components
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, _ in matched:
        ra, rb = find(a["_row_key"]), find(b["_row_key"])
        if ra != rb:
            parent[rb] = ra
    clusters = defaultdict(list)
    for row in candidates:
        if row["_row_key"] in parent:
            clusters[find(row["_row_key"])].append(row)
    groups = []
    for items in clusters.values():
        if len(items) > 1:
            groups.append({"count": len(items), "row_ids": [x["_row_key"] for x in items],
                           "row_indexes": [x["_row_index"] for x in items],
                           "original_ids": [x.get("_original_id") for x in items]})
    return groups, {"mode": "deep", "eligible_rows": len(candidates), "sampled_rows": len(candidates),
                    "skipped_rows": skipped, "candidate_pairs_generated": pairs,
                    "candidate_pairs_compared": compared, "matches": len(matched),
                    "threshold": threshold, "truncated": truncated,
                    "coverage": round(len(candidates) / len(rows), 6) if rows else 0.0,
                    "uncovered_reason": "max_rows" if skipped else None}


def _near_duplicate_groups(rows, threshold=0.9, max_rows=12000, max_pairs=50000, scan_mode="quick"):
    if scan_mode == "deep":
        return _minhash_near_groups(rows, threshold=threshold, max_rows=max_rows, max_pairs=max_pairs)
    """Bounded quick shortlist; never an O(n^2) full comparison."""
    eligible = [r for r in rows if len(_norm(r.get("claim") or r.get("evidence"))) >= 20]
    candidates = list(eligible)
    skipped = 0
    if len(candidates) > max_rows:
        step = max(1, len(candidates) // max_rows)
        skipped = len(candidates) - len(candidates[::step])
        candidates = candidates[::step]
    buckets = defaultdict(list)
    grams_cache = {}
    for r in candidates:
        text = _norm(r.get("claim")) + "\n" + _norm(r.get("evidence"))[:2000]
        grams = {text[i:i + 3] for i in range(max(0, len(text) - 2))}
        grams_cache[r["_row_key"]] = grams
        if not grams:
            continue
        keys = {text[:12], text[-12:]}
        for key in keys:
            if key:
                buckets[hashlib.sha1(key.encode("utf-8")).hexdigest()].append(r)
    pairs = 0
    seen_pairs = set()
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for bucket in buckets.values():
        if len(bucket) < 2:
            continue
        if len(bucket) > 80:
            bucket = bucket[:80]
        for i in range(len(bucket)):
            for j in range(i + 1, len(bucket)):
                a, b = bucket[i], bucket[j]
                key = tuple(sorted((a["_row_key"], b["_row_key"])))
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                pairs += 1
                if pairs > max_pairs:
                    break
                ga, gb = grams_cache.get(a["_row_key"]) or set(), grams_cache.get(b["_row_key"]) or set()
                if not ga or not gb:
                    continue
                sim = len(ga & gb) / float(len(ga | gb))
                if sim >= threshold:
                    union(a["_row_key"], b["_row_key"])
            if pairs > max_pairs:
                break
        if pairs > max_pairs:
            break
    clusters = defaultdict(list)
    for row in candidates:
        if row["_row_key"] in parent:
            clusters[find(row["_row_key"])].append(row)
    out = []
    for items in clusters.values():
        if len(items) > 1:
            out.append({"count": len(items), "row_ids": [x["_row_key"] for x in items],
                        "row_indexes": [x["_row_index"] for x in items],
                        "original_ids": [x.get("_original_id") for x in items]})
    return out, {"mode": "quick", "eligible_rows": len(eligible), "sampled_rows": len(candidates), "skipped_rows": skipped,
                 "candidate_pairs_generated": pairs, "candidate_pairs_compared": pairs,
                 "matches": len(out), "threshold": threshold,
                 "capped": pairs > max_pairs, "truncated": pairs > max_pairs,
                 "coverage": round(len(candidates) / len(rows), 6) if rows else 0.0,
                 "coverage_of_eligible": round(len(candidates) / len(eligible), 6) if eligible else 0.0,
                 "uncovered_reason": "max_rows" if skipped else ("ineligible_short_rows" if len(candidates) < len(rows) else ("max_pairs" if pairs > max_pairs else None)),
                 "excluded_short_rows": len(rows) - len(eligible)}


def _missing_fields(rows):
    checks = {"id": lambda r: r.get("_original_id") is not None and str(r.get("_original_id")) != "",
              "claim": lambda r: bool(str(r.get("claim") or "").strip()),
              "evidence": lambda r: bool(str(r.get("evidence") or "").strip()),
              "gold": lambda r: r.get("gold") is not None and str(r.get("gold")) != ""}
    out = {}
    for field, fn in checks.items():
        row_ids = [r["_row_key"] for r in rows if not fn(r)]
        if row_ids:
            out[field] = row_ids
    return out


def _label_conflicts(rows):
    by_text = defaultdict(list)
    for row in rows:
        text = _norm(row.get("claim")) + "\n" + _norm(row.get("evidence"))
        by_text[text].append(row)
    conflicts = []
    for text, items in by_text.items():
        labels = sorted({str(x.get("gold")) if x.get("gold") is not None else "<none>" for x in items})
        if len(labels) > 1:
            conflicts.append({"text_sha": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
                              "labels": labels, "n_labels": len(labels),
                              "row_ids": [x["_row_key"] for x in items],
                              "row_indexes": [x["_row_index"] for x in items],
                              "original_ids": [x.get("_original_id") for x in items]})
    return conflicts


def _ids_from_examples(report, rows_by_key):
    ids = []
    for values in (report.get("examples") or {}).values():
        for item in values or []:
            if isinstance(item, dict) and item.get("id") is not None:
                ids.append(str(item["id"]))
    return list(dict.fromkeys(ids))[:500]


def _source_rows(rows, train_sources):
    if not train_sources:
        return []
    wanted = {str(x) for x in train_sources}
    return [r for r in rows if str(r.get("source") or r.get("source_family") or "") in wanted]


def _review_items(rows, audit, conflicts, provenance, contamination, near_groups, near_meta):
    items = []
    for group in _duplicate_id_groups(rows):
        items.append({"issue_code": "DUPLICATE_ID", "severity": "high",
                      "row_ids": group["row_ids"], "row_indexes": group["row_indexes"],
                      "evidence": group, "suggested_action": "合并或重新分配 id 后人工复核",
                      "status": "open"})
    for group in _duplicate_content_groups(rows):
        items.append({"issue_code": "DUPLICATE_CONTENT", "severity": "high",
                      "row_ids": group["row_ids"], "row_indexes": group["row_indexes"],
                      "evidence": group, "suggested_action": "确认是否保留重复内容并人工复核",
                      "status": "open"})
    for group in near_groups:
        items.append({"issue_code": "NEAR_DUPLICATE", "severity": "medium",
                      "row_ids": group["row_ids"], "row_indexes": group["row_indexes"],
                      "evidence": group, "suggested_action": "人工查看近似文本，确认是否重复或同源",
                      "status": "open"})
    for field, ids in _missing_fields(rows).items():
        items.append({"issue_code": "MISSING_FIELD", "severity": "high" if field in ("id", "gold") else "medium",
                      "row_ids": ids, "evidence": {"field": field, "n": len(ids)},
                      "suggested_action": "补齐字段或从评测集排除", "status": "open"})
    for conflict in conflicts:
        items.append({"issue_code": "LABEL_CONFLICT", "severity": "high",
                      "row_ids": conflict.get("row_ids") or [], "row_indexes": conflict.get("row_indexes") or [],
                      "evidence": conflict, "suggested_action": "人工确认 gold 标签，保留原始记录",
                      "status": "open"})
    for item in (audit.get("conflict_items") or []):
        rid = item.get("id")
        if rid is None:
            continue
        items.append({"issue_code": "CONFLICT_SIGNAL", "severity": "medium",
                      "row_ids": [str(rid)], "evidence": item,
                      "suggested_action": "抽查 claim/evidence 是否自相矛盾", "status": "open"})
    if contamination.get("status") == "COMPUTED":
        for name, report in (contamination.get("sets") or {}).items():
            flags = report.get("flags") or {}
            if flags.get("exact_claim", 0) or flags.get("near_claim", 0) or flags.get("near_dup_claim", 0):
                items.append({"issue_code": "TRAIN_EVAL_CONTAMINATION", "severity": "high",
                              "row_ids": _ids_from_examples(report, {}),
                              "evidence": {"set": name, "flags": flags},
                              "suggested_action": "从 eval 移除污染样本或从 train 剔除", "status": "open"})
    if provenance.get("status") == "COMPUTED":
        train_sources = provenance.get("train_sources") or []
        for name, report in (provenance.get("sets") or {}).items():
            if report.get("missing_source") or report.get("source_in_train"):
                related = _source_rows(rows, report.get("source_in_train") or train_sources)
                items.append({"issue_code": "PROVENANCE_MISSING", "severity": "medium",
                              "row_ids": [r["_row_key"] for r in related] or [r["_row_key"] for r in rows[:50]],
                              "evidence": {"set": name, "report": report},
                              "suggested_action": "补充来源/split 记录，禁止跨域复用", "status": "open"})
    # remove empty row_ids for global-only items by attaching explicit row coverage
    for item in items:
        if not item.get("row_ids"):
            item["row_ids"] = [r["_row_key"] for r in rows[:50]]
    row_by_key = {r["_row_key"]: r for r in rows}
    for item in items:
        keys = [str(x) for x in (item.get("row_ids") or [])]
        item["row_indexes"] = item.get("row_indexes") or [
            row_by_key[x]["_row_index"] for x in keys if x in row_by_key]
        item["original_ids"] = item.get("original_ids") or [
            row_by_key[x].get("_original_id") for x in keys if x in row_by_key]
        item["occurrences"] = [row_by_key[x].get("_occurrence", 0) for x in keys if x in row_by_key]
        item["stable_record_ids"] = [
            {"row_key": x, "row_index": row_by_key[x]["_row_index"],
             "original_id": row_by_key[x].get("_original_id"),
             "occurrence": row_by_key[x].get("_occurrence", 0)}
            for x in keys if x in row_by_key]
        if item["stable_record_ids"]:
            item["locator"] = item["stable_record_ids"][0]
    return items


def diagnose_dataset(dataset_path, train_path=None, version_root=None,
                     text_field="evidence", near_threshold=0.9,
                     claim_field=None, evidence_field=None, label_field=None,
                     dataset_id=None, review_root=None, scan_mode="quick",
                     max_rows=None, review_page=1, review_page_size=100):
    raw_rows = _read_jsonl(dataset_path)
    rows, field_map = _canonical_rows(raw_rows, claim_field, evidence_field, label_field)
    from ._tooling import tool_module
    audit_data = tool_module("audit_data")
    audit, conflict_report = audit_data.audit, audit_data.conflict_report
    audit_result = audit(rows, text_field=text_field, neardup_threshold=near_threshold)
    conflict = conflict_report(rows, text_field=text_field)
    audit_result["conflict_items"] = conflict.get("items") or []
    conflicts = _label_conflicts(rows)
    if max_rows is None:
        max_rows = 40000 if scan_mode == "deep" else 12000
    near_groups, near_meta = _near_duplicate_groups(
        rows, threshold=near_threshold, max_rows=max_rows, scan_mode=scan_mode)
    near_meta["total_rows"] = len(rows)
    near_meta["uncovered_rows"] = max(0, len(rows) - int(near_meta.get("sampled_rows") or 0))
    near_meta["near_duplicate_groups"] = len(near_groups)
    audit_result["near_duplicate_groups"] = len(near_groups)
    audit_result["near_duplicate_meta"] = near_meta
    audit_result["scan"] = near_meta

    contamination = {"status": "NOT_PROVIDED"}
    provenance = {"status": "NOT_PROVIDED"}
    if train_path:
        train_rows = _read_jsonl(train_path)
        contamination_audit = tool_module("contamination_audit").audit
        provenance_audit = tool_module("split_provenance_audit").audit
        contamination = {"status": "COMPUTED",
                         "result": contamination_audit(train_rows, [("eval", rows)])}
        contamination["sets"] = contamination["result"].get("sets") or {}
        provenance = {"status": "COMPUTED",
                      "result": provenance_audit([("eval", rows)], train_rows)}
        provenance["train_sources"] = provenance["result"].get("train_sources") or []
        provenance["sets"] = provenance["result"].get("sets") or {}

    review_items = _review_items(rows, audit_result, conflicts, provenance, contamination, near_groups, near_meta)
    for item in review_items:
        item["dataset_id"] = dataset_id or os.path.abspath(dataset_path)
        item["review_id"] = review_store.review_id(item["dataset_id"], item.get("issue_code"),
                                                   [x.get("row_key") for x in item.get("stable_record_ids") or []]
                                                   or item.get("row_ids"))
    page = max(1, int(review_page or 1))
    page_size = max(1, int(review_page_size or 100))
    start = (page - 1) * page_size
    issue_stats = {}
    severity_stats = {}
    for item in review_items:
        code = item.get("issue_code")
        issue_stats[code] = issue_stats.get(code, 0) + 1
        sev = item.get("severity") or "unknown"
        severity_stats[sev] = severity_stats.get(sev, 0) + 1
    manifest = None
    if version_root:
        current = data_versions.create_version(dataset_path, version_root)
        manifest = current
    result = {
        "schema": "yuejian.data_diagnostics.v1",
        "diagnostics_version": "2.0",
        "p15_version": "3.0",
        "status": "COMPLETED",
        "dataset": os.path.abspath(dataset_path),
        "dataset_id": dataset_id or os.path.abspath(dataset_path),
        "dataset_sha256": data_versions.dataset_fingerprint(dataset_path),
        "n_rows": len(rows),
        "field_map": field_map,
        "audit": audit_result,
        "label_conflicts": conflicts,
        "near_duplicates": near_groups,
        "contamination": contamination,
        "provenance": provenance,
        "review_queue": {"schema": "yuejian.review_queue.v3", "n": len(review_items),
                         "total": len(review_items), "page": page, "page_size": page_size,
                         "items": review_items[start:start + page_size],
                         "has_more": start + page_size < len(review_items),
                         "issue_stats": issue_stats, "severity_stats": severity_stats,
                         "status": "open"},
        "data_version": manifest,
        "limitations": ["duplicate/contamination heuristics are shortlists, not labels",
                        "near-duplicate scan reports sampled/skipped rows and candidate caps explicitly",
                        "no dataset row was modified",
                        "no detection accuracy is claimed without human confirmation"],
    }
    if review_root is not None:
        review_root = os.path.abspath(review_root)
        workspace_root = os.path.dirname(review_root) if os.path.basename(review_root) == "reviews" else review_root
        review_store.save_queue(result["dataset_id"], review_items, cfg={"workspace_root": workspace_root})
        result["review_queue"]["store_root"] = p14_workspace.review_root({"workspace_root": workspace_root})
    return result


def export_review_queue(result, path):
    items = (result.get("review_queue") or {}).get("items") or []
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for item in items:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return os.path.abspath(path)
