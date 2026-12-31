# -*- coding: utf-8 -*-
"""P16-03: deterministic external RAGTruth 200-row subset + prediction adapters.

The subset is selected by sorted numeric id after excluding the P13 50 ids.  The
script does not run any model; it adapts the existing public RAGTruth artifacts
into the product's neutral JSONL schema, so an external user path can be tested
without YueJian labels or server paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os


def _jsonl(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _out_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--references", required=True)
    ap.add_argument("--factcg", required=True)
    ap.add_argument("--lettuce-v2", required=True)
    ap.add_argument("--lettuce-large", required=True)
    ap.add_argument("--exclude", required=True, help="JSONL with P13 ids to exclude")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--limit", type=int, default=200)
    a = ap.parse_args(argv)

    inputs = {str(x.get("id")): x for x in _jsonl(a.inputs) if x.get("id") is not None}
    refs = {str(x.get("id")): x for x in _jsonl(a.references) if x.get("id") is not None}
    excluded = {str(x.get("id")) for x in _jsonl(a.exclude) if x.get("id") is not None}

    def _pred(path, pid):
        p = os.path.join(path, "%s.json" % pid)
        return _read_json(p) if os.path.isfile(p) else None

    candidates = []
    for pid in sorted((x for x in refs if x in inputs), key=lambda z: (int(z) if z.isdigit() else 10**18, z)):
        if pid in excluded:
            continue
        if _pred(a.factcg, pid) is None or _pred(a.lettuce_v2, pid) is None:
            continue
        candidates.append(pid)

    selected = candidates[:a.limit]
    dataset, reference_rows, factcg_rows, v2_rows, large_rows = [], [], [], [], []
    for pid in selected:
        inp = inputs[pid]
        ref = refs[pid]
        gold = "faithful" if bool(ref.get("supported")) else "hallucinated"
        dataset.append({
            "id": pid, "claim": inp.get("claim") or "", "evidence": inp.get("premise") or "",
            "gold": gold, "task": ref.get("task"), "quality": ref.get("quality"),
            "span_count": ref.get("span_count"), "source": "RAGTruth",
        })
        reference_rows.append({"id": pid, "supported": bool(ref.get("supported")),
                               "task": ref.get("task"), "quality": ref.get("quality"),
                               "span_count": ref.get("span_count")})
        f = _pred(a.factcg, pid) or {}
        factcg_rows.append({
            "id": pid, "prediction": "faithful" if bool(f.get("prediction")) else "hallucinated",
            "support_probability": f.get("support_probability"), "status": f.get("status", "missing"),
        })
        for rows, path in ((v2_rows, a.lettuce_v2), (large_rows, a.lettuce_large)):
            p = _pred(path, pid) or {}
            spans = p.get("spans") or []
            rows.append({
                "id": pid, "prediction": "faithful" if not spans else "hallucinated",
                "span_count": len(spans), "status": p.get("status", "missing"),
            })

    os.makedirs(a.out_dir, exist_ok=True)
    _out_jsonl(os.path.join(a.out_dir, "dataset_200.jsonl"), dataset)
    _out_jsonl(os.path.join(a.out_dir, "references_200.jsonl"), reference_rows)
    _out_jsonl(os.path.join(a.out_dir, "pred_factcg.jsonl"), factcg_rows)
    _out_jsonl(os.path.join(a.out_dir, "pred_lettuce_v2_mmbert.jsonl"), v2_rows)
    _out_jsonl(os.path.join(a.out_dir, "pred_lettuce_large.jsonl"), large_rows)
    manifest = {
        "schema": "yuejian.p16.external_manifest.v1",
        "dataset": "RAGTruth public English test (FactCG / TTS-TraceBench output)",
        "selection": "sorted numeric id, exclude P13 50 ids, require both factcg and lettuce_v2 prediction files, first %d" % a.limit,
        "selected_ids": selected,
        "excluded_ids_count": len(excluded),
        "eligible_count": len(candidates),
        "selected_count": len(selected),
        "source_files": {
            "inputs": {"path": os.path.abspath(a.inputs), "sha256": _sha256(a.inputs), "rows": len(inputs)},
            "references": {"path": os.path.abspath(a.references), "sha256": _sha256(a.references), "rows": len(refs)},
            "factcg_dir": os.path.abspath(a.factcg),
            "lettuce_v2_dir": os.path.abspath(a.lettuce_v2),
            "lettuce_large_dir": os.path.abspath(a.lettuce_large),
        },
        "field_mapping": {
            "dataset": {"id": "id", "claim": "claim", "evidence": "premise", "gold": "supported?faithful:hallucinated"},
            "factcg": {"prediction": "prediction?faithful:hallucinated", "support_probability": "support_probability"},
            "lettuce": {"prediction": "spans empty?faithful:hallucinated"},
        },
        "boundary": "Public English external case only; not Cantonese and not a YueJian model result.",
    }
    with open(os.path.join(a.out_dir, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps({"status": "COMPLETED", "selected": len(selected), "out_dir": a.out_dir,
                      "inputs_sha256": manifest["source_files"]["inputs"]["sha256"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
