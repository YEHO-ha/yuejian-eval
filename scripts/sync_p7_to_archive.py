# -*- coding: utf-8 -*-
"""Create the private P7 final delivery package in the research archive.

Path-bounded: writes only under AGENT_0.4.0_20261229.  Excludes local configs,
credentials, weights, caches and temporary outputs.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = os.path.join(os.path.dirname(ROOT), "_build_repo", "deepseek_build_v81",
                       "AGENT_0.4.0_20261229")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_tree(src, dst):
    n = 0
    if not os.path.isdir(src):
        return n
    for base, dirs, names in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", ".git")]
        rel = os.path.relpath(base, src)
        target = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(target, exist_ok=True)
        for name in names:
            if name == "local_config.json":
                continue
            shutil.copy2(os.path.join(base, name), os.path.join(target, name))
            n += 1
    return n


def main():
    os.makedirs(ARCHIVE, exist_ok=True)
    copied = {}
    copied["docs"] = copy_tree(os.path.join(ROOT, "docs", "P7_AGENT_0.4.0_20261229"),
                               os.path.join(ARCHIVE, "DOCS", "P7_AGENT_0.4.0_20261229"))
    copied["agent_py"] = copy_tree(os.path.join(ROOT, "agent"),
                                   os.path.join(ARCHIVE, "SOURCE", "agent"))
    copied["benchmarks"] = copy_tree(os.path.join(ROOT, "agent", "benchmarks"),
                                     os.path.join(ARCHIVE, "SOURCE", "agent", "benchmarks"))
    copied["tests"] = copy_tree(os.path.join(ROOT, "tests"), os.path.join(ARCHIVE, "TESTS"))
    if not os.path.isdir(os.path.join(ROOT, "tests")):
        os.makedirs(os.path.join(ARCHIVE, "TESTS"), exist_ok=True)
        for name in sorted(os.listdir(ROOT)):
            if name.startswith("test_agent_") and name.endswith(".py"):
                shutil.copy2(os.path.join(ROOT, name), os.path.join(ARCHIVE, "TESTS", name))
                copied["tests"] += 1
    for name in ("yuejian_eval.py", "backends.py", "span_backend.py"):
        src = os.path.join(ROOT, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(ARCHIVE, "SOURCE", name))
    copied["scripts"] = 0
    os.makedirs(os.path.join(ARCHIVE, "SCRIPTS"), exist_ok=True)
    for name in ("verify_p6_delivery.py", "sync_p6_to_archive.py", "sync_p7_to_archive.py",
                 "aggregate_p7_results.py", "run_p7_bench.py", "build_p7_tasks.py"):
        src = os.path.join(ROOT, "scripts", name)
        if not os.path.isfile(src):
            src = os.path.join(ROOT, "agent", "benchmarks", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(ARCHIVE, "SCRIPTS", name))
            copied["scripts"] += 1

    files = []
    for base, dirs, names in os.walk(ARCHIVE):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", ".git")]
        for name in names:
            if name in ("SHA256SUMS.txt", "MANIFEST.json"):
                continue
            path = os.path.join(base, name)
            files.append({"path": os.path.relpath(path, ARCHIVE).replace("\\", "/"),
                          "bytes": os.path.getsize(path), "sha256": sha(path)})
    manifest = {
        "package": "AGENT_0.4.0_20261229",
        "agent_version": "0.4.0",
        "package_version": "0.6.0rc1",
        "source_head": "P7 local working tree (code repo not pushed by policy)",
        "frozen_engine_sha256": {
            "yuejian_eval.py": "175c88a9d9526aa8e7544735692742bba2d6e3c378c639fa357fd49825780f09",
            "backends.py": "9608ff67a4e1f3c928e1a1779a40523e31382d4acdf56436e3d263b523988b6c",
            "span_backend.py": "70ddf7877b8a679b79001f05b432520d6af9eec68bcd3841b3929aa41285b28c",
        },
        "copied": copied,
        "files": files,
        "boundaries": ["no model weights", "no local_config.json or credentials",
                       "private archive only; no public code-repo push"],
    }
    with open(os.path.join(ARCHIVE, "MANIFEST.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    with open(os.path.join(ARCHIVE, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join("%s  %s" % (f["sha256"], f["path"]) for f in files) + "\n")
    print(json.dumps({"archive": ARCHIVE, "copied": copied, "files": len(files)},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
