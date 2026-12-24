"""Surface fact-slot consistency features (torch-free).

Cheap, explainable proxies for "does the claim's fact slots appear in the evidence?":
  - numeric mismatch: numerals in the claim that are absent from the evidence
  - char-bigram overlap: |bg(claim) ∩ bg(evidence)| / |bg(claim)|

Measured on official CFEVER test (r147): refutes have 26.2% numeric mismatch vs 9.0% for supports,
and lower overlap (.405 vs .618). These features are informative alone, but a 5-param logistic stack
trained on dev adds only ~+1.2pp over a strong model (the model already captures most of it).

Row: {"claim": "...", "evidence": "..."} or {"evidence": [{"text": ...}, ...]}
Usage:
  python tools/slot_features.py --data rows.jsonl [--out feats.jsonl]
"""
import argparse
import json
import re

NUM = re.compile(r"[0-9]+|[一二三四五六七八九十百千万亿零〇]+")
NEG = ["不", "没", "无", "未", "非", "否", "勿", "莫", "缺乏", "无法", "并非", "不再"]
DIRECTION = ["增加", "减少", "上升", "下降", "增长", "下跌", "提高", "降低", "扩大", "缩小",
             "多于", "少于", "高于", "低于", "大于", "小于", "超过", "不足", "以上", "以下"]
COMPARE = ["最", "更", "较", "相比", "相对", "之一", "唯一", "排名"]


def numerals(text):
    return set(NUM.findall(text or ""))


def char_bigrams(text):
    s = re.sub(r"\s+", "", text or "")
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _evidence_text(row):
    ev = row.get("evidence")
    if isinstance(ev, list):
        return " ".join((e.get("text", "") if isinstance(e, dict) else str(e)) for e in ev)
    return ev or ""


def _hits(words, text):
    return sum(1 for w in words if w in (text or ""))


def features(claim, evidence):
    c_bg, e_bg = char_bigrams(claim), char_bigrams(evidence)
    nc, ne = _hits(NEG, claim), _hits(NEG, evidence)
    return {
        "miss_num": len(numerals(claim) - numerals(evidence)),
        "overlap": round(len(c_bg & e_bg) / max(1, len(c_bg)), 4),
        # polarity/direction proxies: informative for supports-vs-refutes confusion (see CASE_STUDIES 13)
        "neg_claim": nc,
        "neg_evidence": ne,
        "neg_flip": int((nc > 0) != (ne > 0)),
        "direction": int(_hits(DIRECTION, claim) > 0),
        "compare": int(_hits(COMPARE, claim) > 0),
    }


def extract(row):
    out = {"id": row.get("id")}
    out.update(features(row.get("claim", ""), _evidence_text(row)))
    return out


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def aggregate(rows, label_key="label"):
    """Group surface-feature coverage by a row label (e.g. supports/refutes).

    Answers "does my training set actually contain cheap cues for each class?" — e.g. how many refutes
    have numeric mismatch / negation flip / direction / compare, and how many have NONE (require semantics).
    """
    import statistics
    groups = {}
    for r in rows:
        lab = r.get(label_key)
        if lab is None:
            continue
        f = features(r.get("claim", ""), _evidence_text(r))
        groups.setdefault(lab, []).append(f)

    def pct(lst, pred):
        return round(100.0 * sum(1 for x in lst if pred(x)) / len(lst), 2) if lst else 0.0

    out = {}
    for lab, lst in sorted(groups.items(), key=lambda kv: str(kv[0])):
        no_cue = lambda x: (x["miss_num"] == 0 and x["neg_flip"] == 0 and x["direction"] == 0 and x["compare"] == 0)
        out[str(lab)] = {
            "n": len(lst),
            "overlap_mean": round(statistics.mean(x["overlap"] for x in lst), 4),
            "pct_num_mismatch": pct(lst, lambda x: x["miss_num"] > 0),
            "pct_neg_flip": pct(lst, lambda x: x["neg_flip"] == 1),
            "pct_direction": pct(lst, lambda x: x["direction"] == 1),
            "pct_compare": pct(lst, lambda x: x["compare"] == 1),
            "pct_no_surface_cue": pct(lst, no_cue),
        }
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Surface fact-slot consistency features.")
    ap.add_argument("--data", required=True)
    ap.add_argument("--out")
    ap.add_argument("--by-label", default=None, metavar="FIELD",
                    help="group coverage by this row field (e.g. label) and print an aggregate table")
    a = ap.parse_args(argv)
    rows = _load(a.data)
    if a.by_label:
        print(json.dumps({"n": len(rows), "by_label": aggregate(rows, a.by_label)}, ensure_ascii=False, indent=2))
        return 0
    feats = [extract(r) for r in rows]
    print(json.dumps({"n": len(feats), "sample": feats[:2]}, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            for f in feats:
                fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
