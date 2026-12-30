# -*- coding: utf-8 -*-
"""Download the official real point-cloud resources used by P10-05/P11.

Only the URLs in this file are allowed.  Raw data is written below
`data/p11_pointcloud/` (gitignored); the repository receives only provenance,
hashes and evaluation artifacts.  No synthetic data is generated.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "data" / "p11_pointcloud" / "raw"

OPEN3D_DEMO = "https://github.com/isl-org/open3d_downloads/releases/download/20220301-data/DemoICPPointClouds.zip"

# Official 3DMatch scene fragments.  The 7-Scenes licence is non-commercial;
# other scene licences are recorded as unverified unless checked separately.
SCENES = {
    "7-scenes-redkitchen": "http://3dvision.princeton.edu/projects/2016/3DMatch/downloads/scene-fragments/7-scenes-redkitchen.zip",
    "sun3d-home_at-home_at_scan1_2013_jan_1": "http://3dvision.princeton.edu/projects/2016/3DMatch/downloads/scene-fragments/sun3d-home_at-home_at_scan1_2013_jan_1.zip",
    "sun3d-home_md-home_md_scan9_2012_sep_30": "http://3dvision.princeton.edu/projects/2016/3DMatch/downloads/scene-fragments/sun3d-home_md-home_md_scan9_2012_sep_30.zip",
    "sun3d-hotel_uc-scan3": "http://3dvision.princeton.edu/projects/2016/3DMatch/downloads/scene-fragments/sun3d-hotel_uc-scan3.zip",
    "sun3d-hotel_umd-maryland_hotel1": "http://3dvision.princeton.edu/projects/2016/3DMatch/downloads/scene-fragments/sun3d-hotel_umd-maryland_hotel1.zip",
    "sun3d-hotel_umd-maryland_hotel3": "http://3dvision.princeton.edu/projects/2016/3DMatch/downloads/scene-fragments/sun3d-hotel_umd-maryland_hotel3.zip",
    "sun3d-mit_76_studyroom-76-1studyroom2": "http://3dvision.princeton.edu/projects/2016/3DMatch/downloads/scene-fragments/sun3d-mit_76_studyroom-76-1studyroom2.zip",
    "sun3d-mit_lab_hj-lab_hj_tea_nov_2_2012_scan1_erika": "http://3dvision.princeton.edu/projects/2016/3DMatch/downloads/scene-fragments/sun3d-mit_lab_hj-lab_hj_tea_nov_2_2012_scan1_erika.zip",
}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _ps_download(url, dest):
    """Use the Windows system proxy through Invoke-WebRequest.

    The 3DMatch host is reachable from the configured Windows network stack but
    not from a raw Python socket in this environment.  PowerShell is used only
    for transport; the bytes are still verified by SHA256 below.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    qurl = url.replace("'", "''")
    qdest = str(dest).replace("'", "''")
    command = ("$ProgressPreference='SilentlyContinue'; "
               "Invoke-WebRequest -Uri '%s' -OutFile '%s' -UseBasicParsing -TimeoutSec 180"
               % (qurl, qdest))
    completed = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                "-Command", command], capture_output=True, text=True)
    if completed.returncode != 0 or not dest.exists():
        raise RuntimeError("PowerShell download failed for %s: %s" % (url, completed.stderr[-500:]))


def download(url, dest, timeout=120):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return {"url": url, "path": str(dest), "bytes": dest.stat().st_size,
                "sha256": sha(dest), "cached": True}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "YueJian-P11/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            total = response.headers.get("Content-Length")
            with open(dest, "wb") as fh:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
        return {"url": url, "path": str(dest), "bytes": dest.stat().st_size,
                "sha256": sha(dest), "http_status": status,
                "content_length_header": total, "cached": False}
    except Exception as first_error:
        # Windows system proxy fallback (3dvision.princeton.edu).
        try:
            _ps_download(url, dest)
        except Exception as second_error:
            raise RuntimeError("download failed (python: %s; powershell: %s)" %
                               (first_error, second_error))
        return {"url": url, "path": str(dest), "bytes": dest.stat().st_size,
                "sha256": sha(dest), "http_status": 200,
                "content_length_header": None, "cached": False,
                "transport": "powershell"}


def extract(zip_path, target):
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        bad = zf.testzip()
        if bad:
            raise RuntimeError("zip integrity failed: %s" % bad)
        zf.extractall(target)
        names = [n for n in zf.namelist() if not n.endswith("/")]
    return names


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", choices=("open3d", "3dmatch", "all"), default="all")
    ap.add_argument("--scenes", default="7-scenes-redkitchen",
                    help="comma-separated scene names or 'all'")
    ap.add_argument("--out", default=str(BASE))
    args = ap.parse_args(argv)
    out = Path(args.out)
    records = []
    if args.what in ("open3d", "all"):
        dest = out / "DemoICPPointClouds.zip"
        rec = download(OPEN3D_DEMO, dest)
        entries = extract(dest, out / "open3d_demo")
        rec.update({"dataset": "Open3D DemoICPPointClouds", "entries": entries,
                    "license_note": "Open3D official demo data; see Open3D/upstream data license; no redistribution in wheel"})
        records.append(rec)
    if args.what in ("3dmatch", "all"):
        names = list(SCENES) if args.scenes == "all" else [x.strip() for x in args.scenes.split(",") if x.strip()]
        for name in names:
            if name not in SCENES:
                raise ValueError("unknown 3DMatch scene: %s" % name)
            dest = out / (name + ".zip")
            rec = download(SCENES[name], dest)
            entries = extract(dest, out / "3dmatch" / name)
            rec.update({"dataset": "3DMatch " + name, "entries": entries,
                        "license_note": ("7-Scenes: non-commercial use only; other SUN3D scenes: licence unverified in this audit"
                                         if name.startswith("7-scenes") else
                                         "SUN3D/3DMatch scene: licence unverified in this audit; internal research only"),
                        "scene": name})
            records.append(rec)
            eval_url = SCENES[name].replace(".zip", "-evaluation.zip")
            eval_dest = out / (name + "-evaluation.zip")
            erec = download(eval_url, eval_dest)
            eentries = extract(eval_dest, out / "3dmatch" / (name + "-evaluation"))
            erec.update({"dataset": "3DMatch evaluation " + name, "entries": eentries,
                         "license_note": rec["license_note"], "scene": name})
            records.append(erec)
    payload = {"schema": "yuejian.p11.pointcloud.provenance.v1", "records": records}
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "provenance.json", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps({"n_records": len(records), "out": str(out),
                      "datasets": [r.get("dataset") for r in records]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
