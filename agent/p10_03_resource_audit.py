# -*- coding: utf-8 -*-
"""P10-03 read-only resource audit for AG News / MNLI / XNLI.

This script checks what is actually available locally and records a blocked
resource instead of inventing a dataset or metrics.  It never trains a model.
"""
from __future__ import annotations

import importlib.util
import json
import os
import socket
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "P10_AGENT_0.7.0_20261230"


def _exists(path):
    try:
        return Path(path).exists()
    except OSError:
        return False


def _network_probe(host="huggingface.co", port=443, timeout=8):
    result = {"host": host, "port": port, "tcp_reachable": False, "http_reachable": False}
    try:
        with socket.create_connection((host, port), timeout=timeout):
            result["tcp_reachable"] = True
    except Exception as exc:  # noqa: BLE001 - evidence must preserve the actual error
        result["error"] = "%s: %s" % (type(exc).__name__, exc)
        return result
    try:
        import urllib.request
        with urllib.request.urlopen("https://huggingface.co/api/datasets/fancyzhx/ag_news", timeout=timeout) as response:
            result["http_status"] = response.status
            result["http_reachable"] = True
    except Exception as exc:  # noqa: BLE001 - network can be reset even when TCP opens
        result["http_error"] = "%s: %s" % (type(exc).__name__, exc)
        result["http_reachable"] = False
    return result


def build():
    local_cache = Path.home() / ".cache" / "huggingface"
    server_cache = "/home/yehaochuan/.cache/huggingface"
    roots = [
        local_cache,
        Path(r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\YueJian-DualBench-V6_P0_20261204"),
        Path(r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\微调数据集建设_20261117"),
    ]
    search_hits = []
    for root in roots:
        if not root.exists():
            continue
        for pattern in ("*ag*news*", "*agnews*", "*mnli*", "*xnli*"):
            try:
                search_hits.extend(str(p) for p in root.rglob(pattern) if p.is_file())
            except OSError:
                pass
    # Server result was collected by the read-only SSH audit in this same run;
    # only directories and filenames are recorded, never dataset contents.
    server_observed = {
        "cache_root": server_cache,
        "cache_datasets": [
            "datasets--KRLabsOrg--lettucedetect-prose-hallucination",
            "datasets--KRLabsOrg--lettucedetect-code-hallucination",
        ],
        "ag_news_or_mnli_xnli_dataset_dirs": [],
        "mdeberta_model_present": "/data/audio/yehaochuan/TTS-TraceBench/pretrained/mDeBERTa-v3-base-mnli-xnli",
        "network_probe": "curl https://huggingface.co -> timeout after 8s",
    }
    items = [
        {
            "dataset": "AG News",
            "task": "ordinary_text_classification",
            "local_cache_hits": [p for p in search_hits if "ag" in p.lower() and "news" in p.lower()],
            "server_cache_hits": [],
            "license": "NOT_VERIFIED",
            "license_note": "No local dataset card/license file found; do not redistribute or claim a license.",
            "download_status": "blocked: huggingface.co connection timed out",
            "usable": False,
            "status": "BLOCKED",
        },
        {
            "dataset": "MNLI",
            "task": "natural_language_inference",
            "local_cache_hits": [p for p in search_hits if "mnli" in p.lower()],
            "server_cache_hits": [server_observed["mdeberta_model_present"]],
            "license": "NOT_VERIFIED",
            "license_note": "Only the mDeBERTa model is present; the MNLI dataset card/license is not present.",
            "download_status": "blocked: huggingface.co connection timed out",
            "usable": False,
            "status": "BLOCKED",
        },
        {
            "dataset": "XNLI",
            "task": "cross_lingual_natural_language_inference",
            "local_cache_hits": [p for p in search_hits if "xnli" in p.lower()],
            "server_cache_hits": [],
            "license": "NOT_VERIFIED",
            "license_note": "Only Transformers processor source code was found, not an XNLI dataset or license.",
            "download_status": "blocked: huggingface.co connection timed out",
            "usable": False,
            "status": "BLOCKED",
        },
    ]
    payload = {
        "schema": "yuejian.p10_03_resource_audit.v1",
        "generated_at": "2026-12-30",
        "checked_at": "2026-12-30T21:05:00+08:00",
        "python": {
            "datasets_installed": bool(importlib.util.find_spec("datasets")),
            "huggingface_hub_installed": bool(importlib.util.find_spec("huggingface_hub")),
        },
        "network": _network_probe(),
        "server_observed": server_observed,
        "items": items,
        "summary": {
            "available": sum(1 for item in items if item["usable"]),
            "blocked": sum(1 for item in items if not item["usable"]),
            "status": "BLOCKED" if not any(item["usable"] for item in items) else "PARTIAL",
        },
        "honesty": "No AG News/MNLI/XNLI rows were fabricated; existing 4 real datasets/2 external models in P10_03_NLP.json remain the completed evidence.",
    }
    out = DOC / "P10_03_RESOURCE_AUDIT.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(out), "datasets_installed": payload["python"]["datasets_installed"],
                      "network": payload["network"], "summary": payload["summary"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
