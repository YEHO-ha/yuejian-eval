# -*- coding: utf-8 -*-
"""Convert devN03v2b rows to the engine's relation_eval sample schema.

Only field names are mapped; claim text, evidence text/order and gold relation are
preserved exactly. No label changes, no training, no network.
Input:  JSONL with {id, claim, evidence(str), gold}
Output: JSONL with {id, question, answer, evidence:[{id,text}], lang, group_id,
                    split, relation_only, reference:{relation, evidence_ids, spans}}
"""
import json
import sys

src, dst = sys.argv[1], sys.argv[2]
n = 0
with open(dst, "w", encoding="utf-8", newline="\n") as out:
    for line in open(src, encoding="utf-8"):
        if not line.strip():
            continue
        d = json.loads(line)
        row = {
            "id": d["id"],
            "question": "以下主张是否被给定证据支持、反驳或信息不足？",
            "answer": d["claim"],
            "evidence": [{"id": "e1", "text": d["evidence"]}],
            "lang": "zh",
            "group_id": "devN03v2b",
            "split": "dev",
            "relation_only": True,
            "reference": {"relation": d["gold"], "evidence_ids": None, "spans": None},
        }
        out.write(json.dumps(row, ensure_ascii=False) + "\n")
        n += 1
print("rows", n)
