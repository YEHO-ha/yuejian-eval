"""Dev-only generator for the compose demo fixtures. Import-safe (no work at import time).

    python -m yuejian_tools.gen_compose_demo        # after install, if the inputs exist
    python tools/gen_compose_demo.py                # from the source checkout
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]   # <repo>/yuejian-eval  (or site-packages parent when installed)


def main(sr=None, out=None):
    sr = Path(sr) if sr else (ROOT.parent / "_server_run")
    out = Path(out) if out else (ROOT / "examples" / "compose_demo")
    os.makedirs(out, exist_ok=True)
    zh_gold = {json.loads(l)["id"]: json.loads(l) for l in open(os.path.join(sr, "out_n03_q15.jsonl"), encoding="utf-8-sig")}
    cant_gold = {json.loads(l)["id"]: json.loads(l) for l in open(os.path.join(sr, "out_g11_hard.jsonl"), encoding="utf-8-sig")}

    samples, pzh, pyue = [], [], []
    for rid, r in zh_gold.items():
        samples.append({"id": rid, "lang": "zh", "reference": {"relation": r["gold"]}})
        pzh.append({"id": rid, "pred": r["pred"]})
    for rid, r in cant_gold.items():
        samples.append({"id": rid, "lang": "yue", "reference": {"relation": r["gold"]}})
        pyue.append({"id": rid, "pred": r["pred"]})

    def dump(name, rows):
        with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
            for x in rows:
                fh.write(json.dumps(x, ensure_ascii=False) + "\n")

    dump("samples.jsonl", samples)
    dump("pred_zh.jsonl", pzh)
    dump("pred_yue.jsonl", pyue)
    print("samples", len(samples), "zh", len(pzh), "yue", len(pyue))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
