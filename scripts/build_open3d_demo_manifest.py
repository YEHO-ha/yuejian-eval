# -*- coding: utf-8 -*-
"""Build a small real Open3D DemoICPPointClouds manifest from init.log.

The demo ships `init.log` with a provided initial transform, not an official
ground-truth transform.  It is recorded as `init_transform`; RRE/RTE must stay
null for this demo and only ICP convergence/fitness/RMSE are reported.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_init_log(path):
    lines = [line.rstrip("\n\r") for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    out = []
    i = 0
    while i < len(lines):
        head = lines[i].split()
        if len(head) < 2:
            i += 1
            continue
        matrix = [[float(x) for x in lines[i + r].replace(",", " ").split()] for r in range(1, 5)]
        out.append({"source_id": int(head[0]), "target_id": int(head[1]), "init_transform": matrix})
        i += 5
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    demo = Path(args.demo_dir)
    pairs = parse_init_log(demo / "init.log")
    rows = []
    for p in pairs:
        rows.append({"id": "open3d-demo-%d-%d" % (p["source_id"], p["target_id"]),
                     "source": str((demo / ("cloud_bin_%d.pcd" % p["source_id"])).resolve()),
                     "target": str((demo / ("cloud_bin_%d.pcd" % p["target_id"])).resolve()),
                     "init_transform": p["init_transform"],
                     "note": "init.log is a provided initialization, not a ground-truth transform; RRE/RTE are N/A"})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"out": str(out.resolve()), "pairs": len(rows)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
