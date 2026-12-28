# -*- coding: utf-8 -*-
"""Thin span-inference runner for the Evaluation Agent.

It reuses the frozen `span_backend.HFCharSpanBackend`; it only adapts dataset rows and
writes predictions. No training, no metric computation, no engine edits.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from span_backend import HFCharSpanBackend  # noqa: E402


def _rows(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def _sample(row):
    ev = row.get("context") or row.get("evidence") or []
    if isinstance(ev, str):
        ev = [ev]
    texts = [e.get("text", "") if isinstance(e, dict) else str(e) for e in ev]
    return {
        "id": row.get("id"),
        "question": row.get("question") or "以下主张是否被给定段落支持？",
        "answer": row.get("answer") or row.get("claim") or "",
        "context": texts,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-length", type=int, default=2048)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--positive-label", type=int, default=1)
    a = ap.parse_args(argv)
    backend = HFCharSpanBackend(
        a.model, device=a.device, max_length=a.max_length, positive_label=a.positive_label,
        prompt_path=os.path.join(HERE, "examples", "span_w02", "prompt_qa_prompt_cn.txt"),
    )
    rows = _rows(a.dataset)
    tmp = a.out + ".tmp"
    n = 0
    with open(tmp, "w", encoding="utf-8", newline="\n") as out:
        for row in rows:
            sample = _sample(row)
            pred = backend.predict(sample)
            rec = {"id": sample["id"], "status": pred.get("status", "failed"),
                   "spans": pred.get("spans") or [], "model": pred.get("model") or a.model,
                   "reason": pred.get("reason")}
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    os.replace(tmp, a.out)
    print(json.dumps({"out": a.out, "n": n, "model": a.model, "status": "completed"},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
