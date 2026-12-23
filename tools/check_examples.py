"""Validate the public fixture only. Python 3.8+, standard library.

Import-safe: the validation runs in `main()`, never at import time, and it resolves the fixture
from either the source checkout (`<repo>/data/examples.jsonl`) or an installed wheel
(`yuejian_tools/data/examples.jsonl`). `python -m yuejian_tools.check_examples` works after install.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path


def _find_fixture(here=None):
    here = Path(here).resolve() if here else Path(__file__).resolve()
    cands = [
        here.parents[1] / "data" / "examples.jsonl",             # source checkout: <repo>/data/examples.jsonl
        here.parent / "data" / "demo" / "examples.jsonl",        # installed wheel: yuejian_tools/data/demo/examples.jsonl
        here.parent / "data" / "examples.jsonl",                 # installed flat fallback
        here.parents[1] / "data" / "demo" / "examples.jsonl",    # source tree demo subdir
    ]
    for c in cands:
        if c.exists():
            return c
    raise FileNotFoundError("examples.jsonl not found (looked in %s)" % [str(c) for c in cands])


def main(path=None):
    path = Path(path) if path else _find_fixture()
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
