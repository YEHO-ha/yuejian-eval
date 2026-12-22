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


def features(claim, evidence):
    c_bg, e_bg = char_bigrams(claim), char_bigrams(evidence)
    return {
        "miss_num": len(numerals(claim) - numerals(evidence)),
        "overlap": round(len(c_bg & e_bg) / max(1, len(c_bg)), 4),
    }


def extract(row):
    out = {"id": row.get("id")}
    out.update(features(row.get("claim", ""), _evidence_text(row)))
    return out


def _load(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Surface fact-slot consistency features.")
    ap.add_argument("--data", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rows = _load(a.data)
    feats = [extract(r) for r in rows]
    print(json.dumps({"n": len(feats), "sample": feats[:2]}, ensure_ascii=False, indent=2))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            for f in feats:
                fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
