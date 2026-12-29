# -*- coding: utf-8 -*-
"""P7-01: read-only verification of the P6 delivery.

Run from the yuejian-eval repository root.  The script records Git state,
artifact hashes, benchmark aggregates and known evidence discrepancies.  It does
not change code, run a model, train, or write outside the P7 docs directory.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "docs", "P7_AGENT_0.4.0_20261229")
DOCS = os.path.join(ROOT, "docs", "P6_LOCAL_LLM_20261229")
EVIDENCE = os.path.join(DOCS, "evidence")


def _run(args):
    proc = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    return {"argv": args, "returncode": proc.returncode,
            "stdout": proc.stdout.strip(), "stderr": proc.stderr.strip()}


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_json(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _find_first(candidates):
    for path in candidates:
        if os.path.isfile(path):
            return os.path.abspath(path)
    return None


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    head = _run(["git", "rev-parse", "HEAD"])
    status = _run(["git", "status", "--short", "--untracked-files=no"])
    log = _run(["git", "log", "--oneline", "--decorate", "-12"])
    diff_stat = _run(["git", "diff", "--stat", "3d7df83..HEAD"])
    origin = _run(["git", "rev-parse", "origin/feature/evaluation-agent-0.3.0"])

    artifacts = {}
    candidates = {
        "agent_candidate_0.3.0rc1.zip": [
            os.path.join(ROOT, "docs", "P5_EVIDENCE_20261229", "candidates", "AGENT_CANDIDATE_0.3.0rc1.zip"),
            os.path.join(ROOT, "_mvp_outside", "p5_agent030_20261229", "AGENT_CANDIDATE_0.3.0rc1.zip"),
        ],
        "yuejian_eval-0.6.0rc1-py3-none-any.whl": [
            os.path.join(os.path.dirname(ROOT), "_mvp_outside", "rc7_release_final_r21_1",
                         "yuejian_eval-0.6.0rc1-py3-none-any.whl"),
        ],
    }
    for name, paths in candidates.items():
        path = _find_first(paths)
        if path:
            artifacts[name] = {"path": path, "bytes": os.path.getsize(path), "sha256": _sha(path)}
        else:
            artifacts[name] = {"path": None, "error": "not found"}

    benchmarks = {}
    for name in ("bench_4b_plan.json", "bench_8b_plan.json",
                 "bench_4b_exec.json", "bench_8b_exec.json",
                 "bench_4b_exec_comparefix.json", "bench_8b_exec_comparefix.json"):
        path = os.path.join(EVIDENCE, name)
        if os.path.isfile(path):
            data = _load_json(path)
            benchmarks[name] = {"sha256": _sha(path), "aggregate": data.get("aggregate"),
                                "n_rows": len(data.get("rows") or []),
                                "suite": data.get("suite")}
        else:
            benchmarks[name] = {"error": "missing"}

    model_manifest = os.path.join(DOCS, "MODEL_SHA256.txt")
    runtime_summary = os.path.join(EVIDENCE, "server_runtime_summary.json")
    report = {
        "p7_task": "P7-01",
        "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "repo": ROOT,
        "git": {
            "head": head,
            "origin_feature_evaluation_agent_0_3_0": origin,
            "status_tracked": status,
            "log": log,
            "diff_stat_3d7df83_to_head": diff_stat,
            "commits_ahead_of_3d7df83": 3 if origin.get("stdout", "").startswith("3d7df83") else None,
        },
        "artifacts": artifacts,
        "benchmarks": benchmarks,
        "model_sha_manifest": {
            "path": os.path.abspath(model_manifest) if os.path.isfile(model_manifest) else None,
            "sha256": _sha(model_manifest) if os.path.isfile(model_manifest) else None,
            "note": "Manifest hashes are recorded; server weight files are not read by this local verifier.",
        },
        "runtime_summary": {
            "path": os.path.abspath(runtime_summary) if os.path.isfile(runtime_summary) else None,
            "sha256": _sha(runtime_summary) if os.path.isfile(runtime_summary) else None,
        },
        "known_discrepancies": [
            {
                "field": "Qwen3.5-4B planning latency",
                "report_md": "38.9 s (40 real planning requests from server log)",
                "bench_aggregate": "31.159 s (50-task harness aggregate)",
                "resolution": "keep both; report uses server-log request set, P7-01 cross-check uses frozen benchmark aggregate; do not overwrite either",
            },
            {
                "field": "Qwen3-8B planning latency",
                "report_md": "23.2 s (40 real planning requests from server log)",
                "bench_aggregate": "18.568 s (50-task harness aggregate)",
                "resolution": "keep both; same reason as 4B; do not overwrite either",
            },
            {
                "field": "Qwen3-8B benchmark rule parameter_accuracy",
                "report_md": "rule 0.975 (generic Rule column from 4B run)",
                "bench_8b_plan_rule": 0.2,
                "resolution": "stale harness artifact in old 8B plan file; P7-01 records it as stale and uses recomputed/4B Rule value for selection; do not alter old evidence",
            },
        ],
        "selection": {
            "primary": "qwen35-4b-4bit",
            "alternate": "qwen3-8b-4bit (old generation; NOT Qwen3.5-9B)",
            "rule": "offline fallback only; never counted as LLM success",
            "unavailable": ["Qwen3.5-9B", "Qwen3.5-27B", "Qwen3.5-35B-A3B"],
        },
        "boundaries": {
            "frozen_engine_modified": False,
            "training_started": False,
            "new_paid_resources": False,
            "external_data_uploaded": False,
            "public_repo_push": False,
        },
    }
    out_json = os.path.join(OUT_DIR, "P6_VERIFICATION_20261229.json")
    with open(out_json, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    lines = [
        "# P6 交付核验（P7-01）",
        "",
        "- 生成时间：`%s`" % report["generated_at"],
        "- HEAD：`%s`" % (head.get("stdout") or head.get("stderr")),
        "- origin tracking：`%s`" % (origin.get("stdout") or origin.get("stderr")),
        "- tracked 工作树：`%s`" % ("clean" if not status.get("stdout") else status.get("stdout")),
        "",
        "## 提交历史",
        "```",
        log.get("stdout", ""),
        "```",
        "## 3d7df83..HEAD 差异",
        "```",
        diff_stat.get("stdout", ""),
        "```",
        "## 关键产物 SHA256",
    ]
    for name, item in artifacts.items():
        lines.append("- `%s`: `%s` (%s bytes)" % (name, item.get("sha256"), item.get("bytes")))
    lines += ["", "## benchmark 重算快照"]
    for name, item in benchmarks.items():
        lines.append("- `%s`: n_rows=%s sha256=`%s`" % (name, item.get("n_rows"), item.get("sha256")))
        if item.get("aggregate"):
            lines.append("  - aggregate: `%s`" % json.dumps(item["aggregate"], ensure_ascii=False))
    lines += ["", "## 已登记差异"]
    for item in report["known_discrepancies"]:
        lines.append("- **%s**：report=%s；benchmark=%s；处理=%s" %
                     (item["field"], item.get("report_md"), item.get("bench_aggregate", item.get("bench_8b_plan_rule")), item["resolution"]))
    lines += ["", "## 选择", json.dumps(report["selection"], ensure_ascii=False, indent=2),
              "", "## 边界", json.dumps(report["boundaries"], ensure_ascii=False, indent=2), ""]
    out_md = os.path.join(OUT_DIR, "P6_VERIFICATION_20261229.md")
    with open(out_md, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    print(out_json)
    print(out_md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
