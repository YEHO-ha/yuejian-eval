# -*- coding: utf-8 -*-
"""P14 human-review ledger for data-diagnostics findings.

A decision is append-only JSONL.  The original dataset is never touched; the
exported queue is a merge of the latest snapshot and the latest decision per
finding.
"""
from __future__ import annotations

import hashlib
import json
import os
import time

from .contracts import AgentError
from . import p14_workspace

VALID_STATUS = ("open", "confirmed", "ignored", "needs_fix")


def _decision_path(cfg=None):
    return os.path.join(p14_workspace.review_root(cfg), "review_decisions.jsonl")


def _queue_dir(cfg=None):
    root = os.path.join(p14_workspace.review_root(cfg), "queues")
    os.makedirs(root, exist_ok=True)
    return root


def _load_jsonl(path):
    out = []
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    return out


def _append(path, row):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def dataset_key(value):
    return hashlib.sha256(str(value or "unknown").encode("utf-8")).hexdigest()[:16]


def review_id(dataset_id, issue_code, row_ids):
    text = "%s|%s|%s" % (dataset_id or "", issue_code or "", ",".join(sorted(str(x) for x in row_ids or [])))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]


def save_queue(dataset_id, items, cfg=None):
    """Persist the latest diagnostic snapshot for later review."""
    os.makedirs(_queue_dir(cfg), exist_ok=True)
    key = dataset_key(dataset_id)
    path = os.path.join(_queue_dir(cfg), key + ".jsonl")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for item in items or []:
            item = dict(item)
            item["review_id"] = review_id(dataset_id, item.get("issue_code"), item.get("row_ids"))
            item["dataset_id"] = dataset_id
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return {"path": path, "n": len(items or [])}


def load_queue(dataset_id, cfg=None):
    key = dataset_key(dataset_id)
    return _load_jsonl(os.path.join(_queue_dir(cfg), key + ".jsonl"))


def _latest_decisions(cfg=None):
    latest = {}
    for row in _load_jsonl(_decision_path(cfg)):
        if row.get("review_id"):
            latest[row["review_id"]] = row
    return latest


def list_reviews(dataset_id=None, issue_code=None, status=None, cfg=None,
                 page=None, page_size=None, keyword=None):
    latest = _latest_decisions(cfg)
    out = []
    if dataset_id:
        queues = [load_queue(dataset_id, cfg)]
    else:
        root = os.path.join(p14_workspace.review_root(cfg), "queues")
        queues = []
        if os.path.isdir(root):
            for name in sorted(os.listdir(root)):
                if name.endswith(".jsonl"):
                    queues.append(_load_jsonl(os.path.join(root, name)))
    needle = str(keyword or "").strip().lower()
    for items in queues:
        for item in items:
            merged = dict(item)
            dec = latest.get(item.get("review_id"))
            if dec:
                merged.update({"status": dec.get("status"), "note": dec.get("note", ""),
                               "reviewer": dec.get("reviewer"), "updated_at": dec.get("updated_at")})
            merged.setdefault("status", "open")
            if issue_code and merged.get("issue_code") != issue_code:
                continue
            if status and merged.get("status") != status:
                continue
            if needle:
                haystack = " ".join(str(merged.get(k) or "") for k in (
                    "review_id", "issue_code", "suggested_action", "row_ids", "row_keys",
                    "original_ids", "row_indexes"))
                if needle not in haystack.lower():
                    continue
            out.append(merged)
    counts = {}
    status_counts = {x: 0 for x in VALID_STATUS}
    for item in out:
        code = item.get("issue_code")
        counts[code] = counts.get(code, 0) + 1
        st = item.get("status") or "open"
        status_counts[st] = status_counts.get(st, 0) + 1
    if page is not None or page_size is not None:
        page = max(1, int(page or 1))
        page_size = max(1, int(page_size or 50))
        start = (page - 1) * page_size
        return {"items": out[start:start + page_size], "total": len(out), "page": page,
                "page_size": page_size, "has_more": start + page_size < len(out),
                "issue_stats": counts, "status_stats": status_counts}
    return out


def decide(review_id_value, status, note="", reviewer="local-user", cfg=None):
    status = str(status or "")
    if status not in VALID_STATUS:
        raise AgentError("review status must be one of %s" % (VALID_STATUS,))
    row = {"schema": "yuejian.review_decision.v1", "review_id": review_id_value,
           "status": status, "note": str(note or ""), "reviewer": str(reviewer or "local-user"),
           "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    _append(_decision_path(cfg), row)
    return row


def export(dataset_id, path, cfg=None):
    items = list_reviews(dataset_id=dataset_id, cfg=cfg)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for item in items:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return {"path": os.path.abspath(path), "n": len(items)}
