"""Validate the public fixture only. Python 3.8+, standard library."""
import json
from collections import Counter, defaultdict
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "data" / "examples.jsonl"
labels = {"supports", "refutes", "insufficient"}
groups = defaultdict(list)
seen = set()
for line, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
    row = json.loads(raw)
    ref = row["reference"]
    ids = [e["id"] for e in row["evidence"]]
    label = ref["relation"]
    if row["id"] in seen or label not in labels or ids != ["E1"]:
        raise ValueError(f"Bad ID, label or evidence at line {line}")
    seen.add(row["id"])
    if ref["evidence_ids"] != ([] if label == "insufficient" else ids):
        raise ValueError(f"Invalid citation at line {line}")
    if len(ref["spans"]) != int(label == "refutes"):
        raise ValueError(f"Unexpected span count at line {line}")
    for span in ref["spans"]:
        a, b = span["start"], span["end"]
        if not 0 <= a < b <= len(row["answer"]) or row["answer"][a:b] != span["text"]:
            raise ValueError(f"Bad Unicode offsets at line {line}")
    groups[row["group_id"], row["lang"]].append(row)

if len(seen) != 36 or Counter(lang for _, lang in groups) != {"zh": 4, "yue": 4, "en": 4}:
    raise ValueError("Unexpected size or language distribution")
for key, rows in groups.items():
    if len(rows) != 3 or {r["reference"]["relation"] for r in rows} != labels:
        raise ValueError(f"Missing relation in {key}")
    if len({(r["question"], r["answer"]) for r in rows}) != 1:
        raise ValueError(f"Question or answer changed in {key}")
    if len({r["evidence"][0]["text"] for r in rows}) != 3:
        raise ValueError(f"Duplicate evidence in {key}")
print("OK: 36 examples, 12 contrast sets, 3 languages")
