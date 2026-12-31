# -*- coding: utf-8 -*-
import json
import sys

sys.path.insert(0, "/tmp/yj_soft/w02")
from span_backend import HFCharSpanBackend, char_span_prf

MODEL = "/data/audio/yehaochuan/v84work/span_model_bio"
DATA = "/data/audio/yehaochuan/v84work/yue_eval/yue_misattr_eval.jsonl"
OUT = "/tmp/p15_eval/span_misattr_pred.jsonl"
REPORT = "/tmp/p15_eval/span_misattr_report.json"

rows = []
with open(DATA, encoding="utf-8") as fh:
    for line in fh:
        if line.strip():
            rows.append(json.loads(line))

backend = HFCharSpanBackend(
    MODEL, device="cuda:6", max_length=1024,
    prompt_path="/tmp/yj_soft/w02/prompt_qa_prompt_cn.txt", min_prob=0.0)
preds = {}
with open(OUT, "w", encoding="utf-8") as out:
    for i, row in enumerate(rows):
        item = {"id": row.get("id"), "answer": row.get("answer") or "",
                "evidence": [row.get("evidence") or ""]}
        result = backend.predict(item)
        preds[row["id"]] = result
        out.write(json.dumps({"id": row.get("id"), "status": result.get("status"),
                              "spans": result.get("spans"), "reason": result.get("reason")},
                             ensure_ascii=False) + "\n")
        if (i + 1) % 100 == 0:
            print("progress", i + 1, flush=True)

gold_rows = [{"id": r.get("id"), "answer": r.get("answer") or "",
              "gold_spans": r.get("spans") or []} for r in rows]
report = char_span_prf(gold_rows, preds)
report["model"] = MODEL
report["dataset"] = DATA
report["n_input"] = len(rows)
with open(REPORT, "w", encoding="utf-8") as fh:
    json.dump(report, fh, ensure_ascii=False, indent=2)
print("SPAN_REPORT", json.dumps(report, ensure_ascii=False), flush=True)
