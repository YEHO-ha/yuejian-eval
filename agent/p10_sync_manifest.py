# -*- coding: utf-8 -*-
"""Append reproducible P10 sync data to the P10-01 evidence file."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "P10_AGENT_0.7.0_20261230"
TARGET = DOC / "P10_01_SYNC.json"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p10-commit", required=True)
    ap.add_argument("--remote-branch", default="agent/evaluation-agent-0.7.0")
    ap.add_argument("--remote-head", default="")
    ap.add_argument("--readback", default="")
    args = ap.parse_args()
    data = json.loads(TARGET.read_text(encoding="utf-8"))
    files = []
    for path in sorted(DOC.rglob("*")):
        if not path.is_file() or path.name == TARGET.name:
            continue
        files.append({"path": str(path.relative_to(ROOT)).replace("\\", "/"),
                      "sha256": sha256(path), "bytes": path.stat().st_size})
    wheel = ROOT / "dist_p10" / "yuejian_eval-0.7.0rc1-py3-none-any.whl"
    data.update({
        "p10_source_branch": "feature/evaluation-agent-0.7.0",
        "p10_code_commit": args.p10_commit,
        "p10_remote_branch": args.remote_branch,
        "p10_remote_head": args.remote_head or None,
        "p10_remote_readback_ls_remote": args.readback or None,
        "p10_wheel": {
            "path": str(wheel.relative_to(ROOT)).replace("\\", "/") if wheel.exists() else None,
            "sha256": sha256(wheel) if wheel.exists() else None,
            "bytes": wheel.stat().st_size if wheel.exists() else None,
        },
        "p10_files": files,
        "p10_file_count": len(files),
        "p10_note": "P10 internal history is pushed only to the private archive; the public source repository receives no internal P10 history.",
    })
    TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"file": str(TARGET), "p10_files": len(files), "p10_remote_head": data["p10_remote_head"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
