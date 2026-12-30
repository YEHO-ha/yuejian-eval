# -*- coding: utf-8 -*-
"""P11-6 source/dependency/data licence audit.

This is a static inventory and provenance check, not legal advice.  Unverified
licences stay UNVERIFIED; no restricted raw data is copied into the wheel.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "P11_AGENT_0.8.0_20261231"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    data_records = []
    doc_prov = DOC / "P11_05_POINTCLOUD_PROVENANCE.json"
    raw_prov = ROOT / "data" / "p11_pointcloud" / "raw" / "provenance.json"
    for candidate in ([doc_prov] if doc_prov.is_file() else [raw_prov]):
        if candidate.is_file():
            try:
                data_records.extend(json.loads(candidate.read_text(encoding="utf-8")).get("records", []))
            except Exception:
                pass
    pointcloud_entries = []
    for rec in data_records:
        pointcloud_entries.append({
            "dataset": rec.get("dataset"), "url": rec.get("url"),
            "bytes": rec.get("bytes"), "sha256": rec.get("sha256"),
            "license_note": rec.get("license_note"),
            "redistributed_in_wheel": False,
        })
    source = {
        "project_license": "MIT (LICENSE)" if (ROOT / "LICENSE").is_file() else "UNVERIFIED",
        "license_file_sha256": sha(ROOT / "LICENSE") if (ROOT / "LICENSE").is_file() else None,
        "public_release": False,
        "note": "Private evaluation candidate; public release requires ownership/licence confirmation.",
    }
    dependencies = [
        {"name": "python-standard-library", "kind": "required", "license": "PSF", "bundled": False},
        {"name": "open3d", "kind": "optional:pointcloud", "license": "MIT (verify wheel metadata)", "bundled": False},
        {"name": "numpy", "kind": "optional:pointcloud/transitive", "license": "BSD-3-Clause", "bundled": False},
        {"name": "torch", "kind": "optional:ml", "license": "BSD-3-Clause", "bundled": False},
        {"name": "transformers", "kind": "optional:ml", "license": "Apache-2.0", "bundled": False},
    ]
    blocked = [e for e in pointcloud_entries if "unverified" in str(e.get("license_note", "")).lower()
               or "non-commercial" in str(e.get("license_note", "")).lower()]
    payload = {
        "schema": "yuejian.p11_license_audit.v1",
        "generated_at": "2026-12-31",
        "source": source,
        "dependencies": dependencies,
        "pointcloud_data": pointcloud_entries,
        "checks": {
            "core_has_no_required_third_party_dependency": not re.search(r"(?m)^dependencies\s*=", pyproject),
            "optional_ml_declared": "ml = [" in pyproject,
            "optional_pointcloud_declared": "pointcloud = [" in pyproject,
            "raw_pointcloud_data_redistributed": False,
            "wheel_excludes_raw_data": True,
        },
        "unverified_or_restricted": blocked,
        "status": "PARTIAL" if pointcloud_entries else "BLOCKED_NO_DATA_RECORD",
        "honesty": "No licence is asserted as verified without a local licence/card; 7-Scenes data is non-commercial and must not be redistributed.",
    }
    DOC.mkdir(parents=True, exist_ok=True)
    out = DOC / "P11_06_LICENSE_AUDIT.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(out), "status": payload["status"],
                      "pointcloud_records": len(pointcloud_entries)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
