# -*- coding: utf-8 -*-
"""Static prompt assembly with a bounded cache.

Only aliases and tool cards are cached; the user request stays a variable.
This avoids rebuilding the same large tool catalogue on every turn without
pretending to count provider-side tokens.
"""
from __future__ import annotations

from functools import lru_cache

from .planner import build_llm_prompt

PROMPT_VERSION = "p8-1"


@lru_cache(maxsize=32)
def _cached(text, aliases, datasets):
    cfg = {"models": {a: {} for a in aliases}, "datasets": {d: "" for d in datasets}}
    return build_llm_prompt(text, cfg)


def build_cached_prompt(text, cfg=None):
    cfg = cfg or {}
    aliases = tuple(sorted((cfg.get("models") or {}).keys()))
    datasets = tuple(sorted((cfg.get("datasets") or {}).keys()))
    return _cached(str(text), aliases, datasets)


def prompt_metrics(text, cfg=None):
    prompt = build_cached_prompt(text, cfg)
    return {"prompt_version": PROMPT_VERSION, "prompt_chars": len(prompt),
            "cache_hit": _cached.cache_info().hits,
            "cache_miss": _cached.cache_info().misses}


def clear_cache():
    _cached.cache_clear()
