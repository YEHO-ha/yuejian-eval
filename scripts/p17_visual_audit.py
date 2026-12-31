# -*- coding: utf-8 -*-
"""P17 screenshot non-blank audit + layout audit export (no visual judgement)."""
from __future__ import annotations

import argparse
import json
import os

from PIL import Image


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args(argv)
    root = os.path.abspath(args.dir)
    acc_path = os.path.join(root, "acceptance.json")
    with open(acc_path, encoding="utf-8") as fh:
        acceptance = json.load(fh)
    layout = acceptance.get("layout_audit") or []
    with open(os.path.join(root, "layout_audit.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"schema": "yuejian.p17.layout_audit.v1",
                   "widths": [1280, 1440, 1600, 1920],
                   "checks": layout,
                   "overflow_count": sum(1 for x in layout if x.get("overflow"))}, fh,
                  ensure_ascii=False, indent=2)
    rows = []
    for name in sorted(os.listdir(root)):
        if not name.lower().endswith(".png"):
            continue
        im = Image.open(os.path.join(root, name)).convert("RGB")
        w, h = im.size
        small = im.resize((max(1, w // 8), max(1, h // 8)))
        pix = list(small.getdata())
        n = len(pix)
        lum = [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in pix]
        rows.append({"file": name, "width": w, "height": h,
                     "mean_luminance": round(sum(lum) / n, 2),
                     "white_fraction": round(sum(1 for x in lum if x > 250) / n, 4),
                     "black_fraction": round(sum(1 for x in lum if x < 5) / n, 4),
                     "non_blank": not (all(x > 250 for x in lum) or all(x < 5 for x in lum))})
    out = {"schema": "yuejian.p17.visual_audit.v1", "screenshots": rows,
           "count": len(rows), "all_non_blank": all(r["non_blank"] for r in rows),
           "note": "Pixel/non-blank audit only. Not a substitute for human visual review; this model has no image input."}
    with open(os.path.join(root, "visual_audit.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["all_non_blank"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
