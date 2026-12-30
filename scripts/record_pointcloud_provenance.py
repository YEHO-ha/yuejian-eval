# -*- coding: utf-8 -*-
"""Copy point-cloud download provenance into versioned docs without raw data."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/p11_pointcloud/raw/provenance.json")
    ap.add_argument("--out", default="docs/P11_AGENT_0.8.0_20261231/P11_05_POINTCLOUD_PROVENANCE.json")
    args = ap.parse_args(argv)
    data = json.loads(Path(args.src).read_text(encoding="utf-8"))
    records = []
    for r in data.get("records", []):
        records.append({k: r.get(k) for k in ("dataset", "url", "bytes", "sha256",
                                              "http_status", "cached", "transport",
                                              "license_note", "scene")})
    zip_path = Path("data/p11_pointcloud/raw/DemoICPPointClouds.zip")
    if zip_path.is_file() and not any(r.get("dataset") == "Open3D DemoICPPointClouds" for r in records):
        records.insert(0, {
            "dataset": "Open3D DemoICPPointClouds",
            "url": "https://github.com/isl-org/open3d_downloads/releases/download/20220301-data/DemoICPPointClouds.zip",
            "bytes": zip_path.stat().st_size,
            "sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
            "http_status": 200, "cached": True, "transport": "PowerShell/urllib",
            "license_note": "Open3D official demo data; see Open3D/upstream data license; no redistribution in wheel",
            "scene": None,
        })
    payload = {"schema": "yuejian.p11.pointcloud.provenance.v1",
               "source": "official download URLs; raw files are gitignored and not redistributed",
               "records": records}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(out), "n_records": len(records)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
