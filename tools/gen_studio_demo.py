"""Generate a self-contained Studio HTML demo (offline, synthetic fixtures).

Run: python tools/gen_studio_demo.py [out.html]
Demonstrates the dashboard (per-class + per-language + status), baseline comparison
(修复 / 退化), and share-safe text toggling. NOT model performance — illustrative only.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import yuejian_eval as y  # noqa: E402


def build():
    samples = {
        "s1": {"id": "s1", "question": "苹果属于什么？", "answer": "苹果是水果", "group_id": "g1", "lang": "zh",
               "evidence": [{"id": "E1", "text": "苹果属于水果。"}],
               "reference": {"relation": "supports", "evidence_ids": ["E1"],
                             "spans": [{"start": 0, "end": 2, "text": "苹果"}]}},
        "s2": {"id": "s2", "question": "会议几点？", "answer": "会议改到四点", "group_id": "g1", "lang": "yue",
               "evidence": [{"id": "E1", "text": "会议由三点改到四点。"}],
               "reference": {"relation": "refutes", "evidence_ids": ["E1"],
                             "spans": [{"start": 0, "end": 2, "text": "会议"}]}},
        "s3": {"id": "s3", "question": "今天天气？", "answer": "天气很热", "group_id": "g2", "lang": "zh",
               "evidence": [{"id": "E1", "text": "今天气温高达三十八度。"}],
               "reference": {"relation": "supports", "evidence_ids": ["E1"],
                             "spans": [{"start": 0, "end": 2, "text": "天气"}]}},
        "s4": {"id": "s4", "question": "何时上线？", "answer": "计划明年上线", "group_id": "g2", "lang": "en",
               "evidence": [{"id": "E1", "text": "证据未提及计划。"}],
               "reference": {"relation": "insufficient", "evidence_ids": [], "spans": []}},
    }
    preds = {
        "s1": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"],
               "spans": [{"start": 0, "end": 2, "text": "苹果"}]},
        "s2": {"status": "completed", "relation": "refutes", "evidence_ids": ["E1"],
               "spans": [{"start": 0, "end": 2, "text": "会议"}]},
        "s3": {"status": "completed", "relation": "refutes", "evidence_ids": ["E1"],
               "spans": [{"start": 0, "end": 2, "text": "天气"}]},
        "s4": {"status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []},
    }
    baseline = {
        "s1": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"],
               "spans": [{"start": 0, "end": 2, "text": "苹果"}]},
        "s2": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"],
               "spans": [{"start": 0, "end": 2, "text": "会议"}]},
        "s3": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"],
               "spans": [{"start": 0, "end": 2, "text": "天气"}]},
        "s4": {"status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []},
    }
    return samples, preds, baseline


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dist", "studio_demo.html")
    samples, preds, baseline = build()
    result = y.summary(samples, preds)
    base = y.summary(samples, baseline)
    base.pop("by_language", None)
    result["baseline"] = base
    result["demo"] = True
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(y.render(result, samples, preds, include_text=True, baseline=baseline))
    print("WROTE", out_path)


if __name__ == "__main__":
    main()
