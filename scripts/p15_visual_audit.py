# -*- coding: utf-8 -*-
"""Pixel-level visual audit for P15 screenshots (not a human visual sign-off)."""
from __future__ import annotations

import argparse
import json
import os

from PIL import Image


def audit(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    px = list(im.getdata())
    total = max(1, len(px))
    luma = 0.0
    white = black = 0
    for r, g, b in px:
        v = 0.2126 * r + 0.7152 * g + 0.0722 * b
        luma += v
        if r >= 245 and g >= 245 and b >= 245:
            white += 1
        if r <= 12 and g <= 12 and b <= 12:
            black += 1
    return {"size": [w, h], "mean_luma": round(luma / total, 1),
            "white_frac": round(white / total, 3), "black_frac": round(black / total, 3)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = {}
    for name in sorted(os.listdir(a.dir)):
        if name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            out[name] = audit(os.path.join(a.dir, name))
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"screenshots": len(out), "out": a.out}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
