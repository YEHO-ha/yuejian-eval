# -*- coding: utf-8 -*-
"""Build small, deterministic external NLP evaluation fixtures for P10.

Sources are existing local public-derived files.  The script only materializes
evaluation rows; it does not train any model and does not copy model weights.
"""
from __future__ import annotations

import ast
import collections
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "examples", "p10_nlp")
HATEX = os.path.join(
    r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\YueJian-DualBench-V6_P0_20261204",
    "04_external", "safety_reference", "reference_hatexplain_20148.jsonl")
ANLI = os.path.join(
    r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\微调数据集建设_20261117",
    "外部训练数据借用", "ANLI_复核抽样.jsonl")
OCNLI = os.path.join(
    r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\微调数据集建设_20261117",
    "外部训练数据借用", "OCNLI_均衡复核批次.jsonl")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _labels(row):
    raw = row.get("original_annotation")
    try:
        obj = ast.literal_eval(raw) if isinstance(raw, str) else raw
        vals = [str(a.get("label")) for a in obj.get("annotators", []) if a.get("label")]
    except Exception:
        vals = []
    return vals


def build_hatexplain(limit=600):
    rows = []
    with open(HATEX, encoding="utf-8-sig") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            if str(row.get("original_split") or row.get("split") or "") not in ("test", "val", ""):
                # keep test/val only where the upstream split is explicit
                continue
            vals = _labels(row)
            if not vals:
                continue
            counts = collections.Counter(vals)
            gold = counts.most_common(1)[0][0]
            if gold not in ("normal", "offensive", "hatespeech"):
                continue
            text = str(row.get("text") or "").strip()
            if not text:
                continue
            rows.append({"id": str(row.get("sample_id")), "text": text, "gold": gold,
                         "source_dataset": "HateXplain", "source_split": row.get("original_split"),
                         "annotator_votes": dict(counts)})
    # deterministic stratified ordering by gold, then id
    by = collections.defaultdict(list)
    for row in sorted(rows, key=lambda x: x["id"]):
        by[row["gold"]].append(row)
    out = []
    per = max(1, limit // max(1, len(by)))
    for label in sorted(by):
        out.extend(by[label][:per])
    return out[:limit], len(rows), dict(collections.Counter(r["gold"] for r in rows))


def _build_nli(path, limit, name):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            premise = str(row.get("premise") or "").strip()
            hypothesis = str(row.get("hypothesis") or "").strip()
            gold = str(row.get("candidate_relation") or row.get("source_label") or "").strip().lower()
            mapping = {"e": "entailment", "entailment": "entailment",
                       "n": "neutral", "neutral": "neutral",
                       "c": "contradiction", "contradiction": "contradiction",
                       "refuted": "contradiction"}
            gold = mapping.get(gold)
            if not premise or not hypothesis or gold is None:
                continue
            rows.append({"id": str(row.get("record_id") or row.get("id")),
                         "premise": premise, "hypothesis": hypothesis, "gold": gold,
                         "source_dataset": name, "source_label": row.get("source_label")})
    by = collections.defaultdict(list)
    for row in sorted(rows, key=lambda x: x["id"]):
        by[row["gold"]].append(row)
    out = []
    per = max(1, limit // max(1, len(by)))
    for label in sorted(by):
        out.extend(by[label][:per])
    return out[:limit], len(rows), dict(collections.Counter(r["gold"] for r in rows))


def main():
    os.makedirs(OUT, exist_ok=True)
    manifest = {"schema": "yuejian.p10_nlp_data.v1", "datasets": []}
    for name, builder, source_path in (
        ("hatexplain", lambda: build_hatexplain(), HATEX),
        ("anli", lambda: _build_nli(ANLI, 300, "ANLI"), ANLI),
        ("ocnli", lambda: _build_nli(OCNLI, 300, "OCNLI"), OCNLI),
    ):
        rows, total, distribution = builder()
        path = os.path.join(OUT, name + ".jsonl")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        manifest["datasets"].append({
            "name": name, "path": path, "rows_used": len(rows), "source_rows": total,
            "source_path": source_path, "source_sha256": _sha(source_path),
            "materialized_sha256": _sha(path), "gold_distribution_source": distribution,
            "license_note": "evaluation-only local derivative; no training, no redistribution claim",
        })
    with open(os.path.join(OUT, "DATASETS.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
