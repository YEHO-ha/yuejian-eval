# -*- coding: utf-8 -*-
"""P13-02B: immutable data-version manifests (never modify the dataset)."""
from __future__ import annotations

import hashlib
import json
import os
import time


def _read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def dataset_fingerprint(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def schema_fingerprint(rows):
    keys = sorted({str(k) for row in rows for k in (row.keys() if isinstance(row, dict) else [])})
    return _sha_bytes(json.dumps(keys, ensure_ascii=False).encode("utf-8"))


def label_distribution(rows):
    counts = {}
    for row in rows:
        value = row.get("gold") if isinstance(row, dict) else None
        if value is None:
            value = row.get("label") if isinstance(row, dict) else None
        key = str(value) if value is not None else "<none>"
        counts[key] = counts.get(key, 0) + 1
    return counts


def create_version(dataset_path, version_root, parent=None, note=""):
    if not os.path.isfile(dataset_path):
        raise FileNotFoundError(dataset_path)
    rows = _read_jsonl(dataset_path)
    manifest = {
        "schema": "yuejian.data_version.v1",
        "dataset": os.path.abspath(dataset_path),
        "file_sha256": dataset_fingerprint(dataset_path),
        "rows_sha256": _sha_bytes(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode("utf-8")),
        "schema_sha256": schema_fingerprint(rows),
        "n_rows": len(rows),
        "label_counts": label_distribution(rows),
        "parent": parent,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "tool_version": "1.0.0b1",
        "note": str(note or ""),
        "read_only_source": True,
    }
    dataset_key = os.path.splitext(os.path.basename(dataset_path))[0]
    out_dir = os.path.join(version_root, dataset_key)
    os.makedirs(out_dir, exist_ok=True)
    version_id = "%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), manifest["file_sha256"][:8])
    path = os.path.join(out_dir, version_id + ".json")
    if os.path.exists(path):
        raise FileExistsError(path)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    latest = os.path.join(out_dir, "latest.json")
    with open(latest, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"version_id": version_id, "manifest": manifest}, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return {"version_id": version_id, "path": path, "latest": latest, "manifest": manifest}


def list_versions(version_root):
    out = []
    if not os.path.isdir(version_root):
        return out
    for name in sorted(os.listdir(version_root)):
        d = os.path.join(version_root, name)
        if not os.path.isdir(d):
            continue
        latest = os.path.join(d, "latest.json")
        if not os.path.isfile(latest):
            continue
        try:
            with open(latest, encoding="utf-8") as fh:
                data = json.load(fh)
            out.append({"dataset_key": name, "version_id": data.get("version_id"),
                        "manifest": data.get("manifest")})
        except (OSError, ValueError):
            continue
    return out
