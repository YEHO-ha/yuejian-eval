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
        "tool_version": "1.0.0b2",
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


def _path_of(value):
    if isinstance(value, dict):
        return value.get("dataset") or (value.get("manifest") or {}).get("dataset")
    return value


def _row_key(row, index):
    if isinstance(row, dict) and row.get("id") is not None and str(row.get("id")) != "":
        return str(row.get("id"))
    return "row:%d" % index


def _row_sig(row):
    return _sha_bytes(json.dumps(row, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def compare_versions(a, b):
    """Compare two dataset paths or version manifests without modifying either."""
    pa, pb = _path_of(a), _path_of(b)
    if not pa or not pb or not os.path.isfile(pa) or not os.path.isfile(pb):
        raise FileNotFoundError("both versions must point to existing dataset files")
    ra, rb = _read_jsonl(pa), _read_jsonl(pb)
    ma = {_row_key(r, i): r for i, r in enumerate(ra) if isinstance(r, dict)}
    mb = {_row_key(r, i): r for i, r in enumerate(rb) if isinstance(r, dict)}
    added = sorted(set(mb) - set(ma))
    removed = sorted(set(ma) - set(mb))
    changed = []
    for key in sorted(set(ma) & set(mb)):
        if _row_sig(ma[key]) != _row_sig(mb[key]):
            fields = []
            all_fields = set(ma[key]) | set(mb[key])
            for field in sorted(all_fields):
                if ma[key].get(field) != mb[key].get(field):
                    fields.append(field)
            changed.append({"id": key, "fields": fields,
                            "old": {f: ma[key].get(f) for f in fields},
                            "new": {f: mb[key].get(f) for f in fields}})
    def _labels(rows):
        return label_distribution(rows)
    def _schema(rows):
        return sorted({str(k) for row in rows if isinstance(row, dict) for k in row})
    return {
        "schema": "yuejian.data_version_diff.v1",
        "a": {"path": os.path.abspath(pa), "file_sha256": dataset_fingerprint(pa),
              "n_rows": len(ra), "labels": _labels(ra), "schema": _schema(ra)},
        "b": {"path": os.path.abspath(pb), "file_sha256": dataset_fingerprint(pb),
              "n_rows": len(rb), "labels": _labels(rb), "schema": _schema(rb)},
        "added": {"count": len(added), "row_ids": added[:500]},
        "removed": {"count": len(removed), "row_ids": removed[:500]},
        "changed": {"count": len(changed), "items": changed[:500]},
        "label_delta": {k: int(_labels(rb).get(k, 0)) - int(_labels(ra).get(k, 0))
                        for k in sorted(set(_labels(ra)) | set(_labels(rb)))},
        "schema_changed": _schema(ra) != _schema(rb),
        "read_only_source": True,
    }
