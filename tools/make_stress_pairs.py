"""Build >=30 multilingual evidence-stress pairs from the synthetic fixtures.

Writes JSONL where each row is a probe with a construction-defined `expected_relation`
and its parent linkage. Usage: python tools/make_stress_pairs.py [out.jsonl]
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import yuejian_eval as y  # noqa: E402


def main():
    samples = y.load(ROOT / "data" / "examples.jsonl")
    edits = json.loads((ROOT / "data" / "edits.json").read_text(encoding="utf-8"))
    pairs = y.build_stress_pairs(samples, manual_edits=edits)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "stress_pairs.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for pair in pairs:
            fh.write(json.dumps(pair, ensure_ascii=False) + "\n")
    langs = Counter(p["lang"] for p in pairs)
    kinds = Counter(p["kind"] for p in pairs)
    print("pairs:", len(pairs), "| languages:", dict(langs), "| kinds:", dict(kinds))
    print("written:", out)


if __name__ == "__main__":
    main()
