# -*- coding: utf-8 -*-
"""P9-05 real external generalization checks.

Only real files actually present on this machine are evaluated.  Missing AG News,
MNLI/XNLI, CIFAR-10, MVTec AD and 3DMatch resources produce an explicit
``BLOCKED`` record; no synthetic stand-in is created.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict

from .generic_eval import run_task
from .plugins import default_registry


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _ragtruth(root):
    base = os.path.join(root, "examples", "ragtruth_generic")
    dataset = os.path.join(base, "ragtruth_generic_dev.jsonl")
    tasks = os.path.join(base, "generic_tasks.json")
    if not os.path.isfile(dataset) or not os.path.isfile(tasks):
        return {"status": "BLOCKED", "reason": "RAGTruth local subset or task config missing"}
    out = {}
    for task_name in ("ragtruth_cls_model", "ragtruth_span_model"):
        target = os.path.join(root, "docs", "P9_AGENT_0.6.0_20261230", "p9_05", task_name)
        try:
            rep = run_task(tasks, task_name, out_dir=target, confirm=True)
            out[task_name] = {"status": "PASS", "metrics": rep.get("metrics"),
                              "run": os.path.join(target, "run.json"),
                              "metrics_path": os.path.join(target, "metrics.json"),
                              "dataset_sha256": _sha(dataset), "dataset_rows": rep.get("n_rows")}
        except Exception as exc:
            out[task_name] = {"status": "FAILED", "reason": "%s: %s" % (type(exc).__name__, exc)}
    return {"status": "PASS" if all(v.get("status") == "PASS" for v in out.values()) else "PARTIAL",
            "dataset": {"name": "RAGTruth", "license": "MIT (upstream subset)", "rows": 50,
                        "path": dataset, "sha256": _sha(dataset)},
            "model": {"name": "lettuce-large", "source": "RAGTruth_Eval",
                      "revision": "bbd77832f52f9bd87546a3924c032467921f5c34",
                      "execution": "external precomputed predictions; no GPU"},
            "results": out}


def _toxicspans():
    path = os.environ.get("P9_TOXICSPANS") or (
        "C:/Users/YEHO/Documents/ChatGPT/粤鉴AI/YueJian-DualBench-V6_P0_20261204/"
        "04_external/safety_reference/reference_toxicspans.jsonl")
    if not os.path.isfile(path):
        return {"status": "BLOCKED", "reason": "ToxicSpans reference file is not present",
                "expected_path": path}
    # A deterministic, non-gold lexical baseline: hidden? We use an explicit
    # weak toxic-lexicon span predictor so the real rows can still be scored.
    lexicon = ["fucking", "fuck", "shit", "bitch", "asshole", "idiot", "stupid",
               "hate", "kill", "violent", "aggressive", "crap"]
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("split") not in (None, "test", "validation", "val"):
                continue
            text = row.get("text") or ""
            spans = []
            low = text.lower()
            for word in lexicon:
                start = 0
                while True:
                    idx = low.find(word, start)
                    if idx < 0:
                        break
                    spans.append({"start": idx, "end": idx + len(word), "text": text[idx:idx + len(word)]})
                    start = idx + len(word)
            rows.append({"id": row.get("sample_id"), "text": text,
                         "gold_spans": row.get("harm_spans") or [], "spans": spans,
                         "split": row.get("split"), "language": row.get("language")})
    if not rows:
        return {"status": "BLOCKED", "reason": "no evaluable ToxicSpans rows found"}
    from .generic_eval import _span_metrics
    pairs = [(r["gold_spans"], r["spans"]) for r in rows]
    metrics = _span_metrics(pairs)
    gold_positive = sum(1 for r in rows if r["gold_spans"])
    return {"status": "PASS",
            "dataset": {"name": "ToxicSpans 2021", "license": "CC0 upstream reference",
                        "rows": len(rows), "gold_positive_rows": gold_positive,
                        "path": path, "sha256": _sha(path),
                        "training_approved": False, "redistribution_approved": False,
                        "evaluation_only": True},
            "model": {"name": "lexical_toxic_lexicon_baseline", "execution": "CPU-only deterministic baseline",
                      "needs_gpu": False, "note": "weak baseline, not a trained model; used to exercise real char-span metrics"},
            "metrics": metrics,
            "scope": "evaluation only; no training, no redistribution"}


def _blocked_dataset(name, reason):
    return {"status": "BLOCKED", "dataset": name, "reason": reason}


def run_all(root):
    rag = _ragtruth(root)
    toxic = _toxicspans()
    plugin = default_registry().validate()
    result = {
        "schema": "yuejian.p9_external_generalization.v1",
        "generated_at": "2026-12-30",
        "A_ag_news": _blocked_dataset("AG News", "dataset not present locally and HF download is blocked in this environment"),
        "B_mnli_xnli": _blocked_dataset("MNLI/XNLI", "dataset not present locally and HF download is blocked in this environment"),
        "C_ragtruth": rag,
        "D_toxicspans": toxic,
        "E_cifar10": _blocked_dataset("CIFAR-10 predictions", "dataset/prediction file not present locally; image metric plugin only contract-tested"),
        "F_mvtec": _blocked_dataset("MVTec AD", "dataset not present locally; anomaly metric plugin only contract-tested"),
        "G_3dmatch": _blocked_dataset("3DMatch", "dataset not present locally; point-cloud registration metric plugin only contract-tested"),
        "plugin_validation": plugin,
        "summary": {
            "real_closed_loops_completed": sum(1 for x in (rag, toxic) if x.get("status") == "PASS"),
            "required_real_closed_loops": 4,
            "non_project_datasets_verified": sum(1 for x in (rag, toxic) if x.get("status") == "PASS"),
            "required_non_project_datasets": 3,
            "non_yuejian_models_verified": 1 if rag.get("status") == "PASS" else 0,
            "required_non_yuejian_models": 2,
            "status": "PARTIAL",
            "blocked": ["A AG News", "B MNLI/XNLI", "E CIFAR-10", "F MVTec AD", "G 3DMatch"],
            "honesty": "Only real local resources are counted; blocked items are not replaced with synthetic data.",
        },
    }
    out_dir = os.path.join(root, "docs", "P9_AGENT_0.6.0_20261230")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "P9_05_EXTERNAL_GENERALIZATION.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path, result


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print(run_all(root)[0])
