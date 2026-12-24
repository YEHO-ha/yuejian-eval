"""CFEVER -> YueJian Eval samples 适配器（relation-only / 句级开源数据集接入）。

CFEVER、RAGTruth-NLI 等是 **句级 relation、无字符 span** 的数据集；工作台 samples schema 要求
relationship==refutes 时必须带合法 span(dict: start/end/text 且 answer[a:b]==text)。
本适配器把 refutes 的 span 设为【整句占位】(start=0,end=len(answer),text=answer)，只为通过 schema 校验；
**span 指标对该类数据无意义，只读关系指标**。supports 用空 span；insufficient 用空 evidence_ids。

CLI: python tools/cfever_to_samples.py IN.jsonl OUT.jsonl
（IN 字段: id, evidence(str), claim, expected|gold）
"""
import json
import sys

REL_LABELS = ("supports", "refutes", "insufficient")


def convert_one(r):
    rel = r.get("expected") or r.get("gold")
    if rel not in REL_LABELS:
        raise ValueError("bad label %r for id %r" % (rel, r.get("id")))
    ans = r["claim"]
    spans = [{"start": 0, "end": len(ans), "text": ans}] if rel == "refutes" else []
    eids = [] if rel == "insufficient" else ["e0"]
    return {
        "id": r["id"],
        "group_id": r.get("group_id") or r["id"],
        "lang": r.get("lang") or "zh",
        "question": "请判断这句话是否被所给证据支持。",
        "answer": ans,
        "evidence": [{"id": "e0", "text": r["evidence"]}],
        "reference": {"relation": rel, "evidence_ids": eids, "spans": spans},
    }


def convert(in_path, out_path):
    n = 0
    with open(in_path, encoding="utf-8-sig") as fin, \
            open(out_path, "w", encoding="utf-8", newline="\n") as f:
        for line in fin:
            if not line.strip():
                continue
            f.write(json.dumps(convert_one(json.loads(line)), ensure_ascii=False) + "\n")
            n += 1
    return n


def main(argv):
    if len(argv) != 3:
        print("usage: cfever_to_samples.py IN.jsonl OUT.jsonl", file=sys.stderr)
        return 2
    n = convert(argv[1], argv[2])
    print("converted", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
