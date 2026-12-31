# -*- coding: utf-8 -*-
"""P14 claim extraction from original answer text with character offsets.

This is a deterministic, explainable heuristic.  It is deliberately labelled
EXPERIMENTAL_HEURISTIC: the acceptance criterion is offset integrity, not claim
extraction accuracy.  A downstream real model can replace the scoring function
without changing this output contract.
"""
from __future__ import annotations

import re

CUE = ("公布", "显示", "通报", "报道", "指出", "报告", "数据", "according", "report",
       "filing", "states", "shows", "data", "according to")
UNIT = ("%", "％", "亿元", "万元", "元", "人", "公里", "km", "percent", "million",
        "billion", "百分点", "倍", "岁", "年", "月", "日")


def split_sentences(text):
    text = str(text or "")
    out = []
    start = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        boundary = False
        if ch in "。！？!?\n":
            boundary = True
        elif ch == "." and (i + 1 >= n or text[i + 1] in " \n") and (i == 0 or not text[i - 1].isdigit()):
            boundary = True
        if boundary:
            seg = text[start:i + 1]
            if seg.strip():
                out.append((start, i + 1, seg))
            start = i + 1
        i += 1
    if start < n and text[start:].strip():
        out.append((start, n, text[start:]))
    return out


def score(segment):
    s = 0
    low = segment.lower()
    if ("%" in segment) or ("％" in segment) or ("percent" in low) or ("百分点" in segment):
        s += 3
    if any(c in segment for c in CUE) or any(k in low for k in ("according", "report", "filing", "states", "shows", "data")):
        s += 2
    if any(u in low for u in UNIT):
        s += 2
    if any(c.isdigit() for c in segment):
        s += 1
    if len(segment.strip()) < 8:
        s -= 2
    if segment.strip().endswith(("?", "？")):
        s -= 1
    return s


def extract_claim(passage):
    """Return the best sentence claim with exact [start, end)."""
    sents = split_sentences(passage)
    best = None
    for (a, b, seg) in sents:
        sc = score(seg)
        key = (sc, b - a)
        if best is None or key > best[0]:
            best = (key, a, b, seg)
    if best is None:
        return None
    _, a, b, seg = best
    lead = len(seg) - len(seg.lstrip())
    claim = seg.strip()
    a2 = a + lead
    b2 = a2 + len(claim)
    return {"claim": claim, "claim_start": a2, "claim_end": b2,
            "method": "heuristic:digit/pct/cue/unit", "n_sentences": len(sents),
            "offset_ok": str(passage)[a2:b2] == claim}


def extract_claims(passage, max_claims=20, min_score=1):
    """Extract multiple candidate claims for a batch workbench."""
    text = str(passage or "")
    out = []
    for (a, b, seg) in split_sentences(text):
        sc = score(seg)
        if sc < min_score:
            continue
        lead = len(seg) - len(seg.lstrip())
        claim = seg.strip()
        if not claim:
            continue
        start = a + lead
        end = start + len(claim)
        out.append({"claim": claim, "claim_start": start, "claim_end": end,
                    "score": sc, "method": "heuristic:digit/pct/cue/unit",
                    "offset_ok": text[start:end] == claim})
    out.sort(key=lambda x: (-x["score"], x["claim_start"]))
    return out[:max_claims]


def extract_answer(answer):
    return extract_claims(answer, max_claims=20, min_score=1)
