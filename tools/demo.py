"""Make two deliberately imperfect runs from public synthetic references."""
import json
from pathlib import Path


def build(source, output):
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    output.mkdir(parents=True, exist_ok=False)
    for name, mistake in (("before", "g01-yue-2"), ("after", "g01-en-2")):
        with (output / f"{name}.jsonl").open("w", encoding="utf-8") as out:
            for row in rows:
                key = row["id"]
                if key == "g02-en-3":
                    continue
                pred = {"id": key, "status": "completed"}
                if key in ("g02-zh-1", "g02-yue-3"):
                    pred["status"] = "failed" if key == "g02-zh-1" else "abstained"
                elif key == mistake:
                    pred.update(relation="supports", spans=[])
                else:
                    ref = row["reference"]
                    pred.update(relation=ref["relation"], spans=ref["spans"])
                print(json.dumps(pred, ensure_ascii=False), file=out)


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python tools/demo.py NEW_DIRECTORY")
    target = Path(sys.argv[1])
    if target.exists():
        raise SystemExit("Choose a new directory to avoid overwriting existing predictions.")
    build(Path(__file__).resolve().parents[1] / "data/examples.jsonl", target)
