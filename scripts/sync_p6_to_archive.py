# -*- coding: utf-8 -*-
"""P7-01: copy the P6 delivery snapshot into the private research archive.

This is an explicitly path-bounded sync helper, not a general git add.  It only
writes under the existing AGENT_0.3.0_20261229 package and intentionally leaves
the archive's unrelated WIP and large temporary directories untouched.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = os.path.join(os.path.dirname(ROOT), "_build_repo", "deepseek_build_v81",
                       "AGENT_0.3.0_20261229")
DOCS_SRC = os.path.join(ROOT, "docs", "P6_LOCAL_LLM_20261229")
DOCS_DST = os.path.join(ARCHIVE, "DOCS", "P6_LOCAL_LLM_20261229")
EVIDENCE_DST = os.path.join(ARCHIVE, "EVIDENCE", "P6_LOCAL_LLM_20261229")
P7_DOCS_SRC = os.path.join(ROOT, "docs", "P7_AGENT_0.4.0_20261229")
P7_DOCS_DST = os.path.join(ARCHIVE, "DOCS", "P7_AGENT_0.4.0_20261229")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_tree(src, dst):
    if not os.path.isdir(src):
        return 0
    os.makedirs(dst, exist_ok=True)
    n = 0
    for base, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache")]
        rel = os.path.relpath(base, src)
        target = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(target, exist_ok=True)
        for name in files:
            if name == "local_config.json":
                continue
            shutil.copy2(os.path.join(base, name), os.path.join(target, name))
            n += 1
    return n


def main():
    if not os.path.isdir(ARCHIVE):
        raise SystemExit("archive package not found: " + ARCHIVE)
    n_docs = copy_tree(DOCS_SRC, DOCS_DST)
    n_evidence = copy_tree(os.path.join(DOCS_SRC, "evidence"), EVIDENCE_DST)
    n_p7 = copy_tree(P7_DOCS_SRC, P7_DOCS_DST)

    source_dst = os.path.join(ARCHIVE, "SOURCE", "agent")
    os.makedirs(source_dst, exist_ok=True)
    n_agent = 0
    for name in sorted(os.listdir(os.path.join(ROOT, "agent"))):
        if not name.endswith(".py"):
            continue
        shutil.copy2(os.path.join(ROOT, "agent", name), os.path.join(source_dst, name))
        n_agent += 1

    tests_dst = os.path.join(ARCHIVE, "TESTS")
    os.makedirs(tests_dst, exist_ok=True)
    n_tests = 0
    for name in sorted(os.listdir(ROOT)):
        if name.startswith("test_agent_") and name.endswith(".py"):
            shutil.copy2(os.path.join(ROOT, name), os.path.join(tests_dst, name))
            n_tests += 1

    # P6 verifier is part of the evidence chain, keep the script with the package.
    scripts_dst = os.path.join(ARCHIVE, "SOURCE", "scripts")
    os.makedirs(scripts_dst, exist_ok=True)
    shutil.copy2(os.path.join(ROOT, "scripts", "verify_p6_delivery.py"),
                 os.path.join(scripts_dst, "verify_p6_delivery.py"))

    files = []
    for base, dirs, names in os.walk(ARCHIVE):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", ".git")]
        for name in names:
            if name in ("SHA256SUMS.txt", "P6_MANIFEST.json"):
                continue
            path = os.path.join(base, name)
            files.append({"path": os.path.relpath(path, ARCHIVE).replace("\\", "/"),
                          "bytes": os.path.getsize(path), "sha256": sha(path)})
    manifest = {
        "p6_source_commit": "25b0c1c2e906a770476d7d195b3d3dec6e6537f5",
        "p6_previous_remote_tracking": "3d7df83b3b0d96d91735ccb9354bdca7b1fdbfe0",
        "p6_source_branch": "feature/evaluation-agent-0.3.0",
        "p6_archive_package": "AGENT_0.3.0_20261229",
        "copied": {"docs": n_docs, "evidence": n_evidence, "p7_docs": n_p7,
                   "agent_py": n_agent, "test_agent_py": n_tests},
        "files": files,
        "selection": {
            "primary": "Qwen3.5-4B 4-bit",
            "alternate": "Qwen3-8B 4-bit (old generation; NOT Qwen3.5-9B)",
            "rule": "offline fallback only",
        },
        "boundaries": ["no model weights in archive", "no local_config.json", "no public push"],
    }
    with open(os.path.join(ARCHIVE, "P6_MANIFEST.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    lines = [("%s  %s" % (item["sha256"], item["path"])) for item in files]
    with open(os.path.join(ARCHIVE, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")

    # Append a P6 section to the package README only once.
    readme = os.path.join(ARCHIVE, "README.md")
    text = open(readme, encoding="utf-8-sig").read() if os.path.isfile(readme) else ""
    marker = "## P6 local LLM delivery (2026-12-29)"
    if marker not in text:
        text = text.rstrip() + "\n\n" + marker + "\n\n" + (
            "- P6 source commit: `25b0c1c2e906a770476d7d195b3d3dec6e6537f5`\n"
            "- P6 docs/evidence: `DOCS/P6_LOCAL_LLM_20261229/`, `EVIDENCE/P6_LOCAL_LLM_20261229/`\n"
            "- P6 verification: `DOCS/P7_AGENT_0.4.0_20261229/P6_VERIFICATION_20261229.md`\n"
            "- Primary local planner: Qwen3.5-4B 4-bit; alternate: Qwen3-8B 4-bit (old generation, not Qwen3.5-9B).\n"
            "- No model weights, no local config credentials, no public push.\n")
        with open(readme, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    print(json.dumps({"archive": ARCHIVE, "copied": manifest["copied"],
                      "files": len(files), "manifest": os.path.join(ARCHIVE, "P6_MANIFEST.json")},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
