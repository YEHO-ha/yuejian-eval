# -*- coding: utf-8 -*-
"""P14 qualifier understanding: time, quantity, negation, condition, exception, scope.

Rule-based and explainable.  Every finding carries the exact character span so
the UI can highlight it.  This module does not decide truth by itself.
"""
from __future__ import annotations

import re

TIME = re.compile(
    r"(?:19|20)\d{2}\s*年?(?:\s*\d{1,2}\s*月)?(?:\s*\d{1,2}\s*日)?"
    r"|\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?"
    r"|\d{1,2}\s*月(?:\s*\d{1,2}\s*日)?"
    r"|(?:今天|昨天|明天|前天|後天|后天|今年|去年|明年|前年|后年|本月|上月|下月|本周|上周|下周)"
    r"|Q[1-4]|第[一二三四1-4]季度"
    r"|(?:last|this|next)\s+(?:year|month|week|quarter)"
    r"|\b(?:19|20)\d{2}\b", re.I)
QUANTITY = re.compile(
    r"(?:约|大约|超過|超过|至少|不足|僅|仅|近|超过|至少|不到|多于|少於|少于)?\s*"
    r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\s*(?:%|％|percent|百分点|亿元|万元|元|人|公里|km|million|billion|倍|岁|年|月|日|个|名|家|次|米|吨)?",
    re.I)
NEGATION = re.compile(r"(?:不|沒|没|無|无|未|非|否|缺乏|無法|无法|並非|并非|不再|not|never|no|none|without)", re.I)
CONDITION = re.compile(r"(?:如果|若|假如|倘若|一旦|只要|除非|unless|if|provided that|on condition that|當.{0,30}?(?:時|的時候)|当.{0,30}?(?:时|的时候))", re.I)
EXCEPTION = re.compile(r"(?:除了?.{0,16}?(?:以外|之外|外)|除.{0,16}?外|except(?: for)?|excluding|with the exception of)", re.I)
SCOPE = re.compile(r"(?:所有|全部|僅|仅|只|部分|多數|多数|大多數|大多数|all|only|some|most|every|any|none)", re.I)


def _find(pattern, text, kind):
    out = []
    for m in pattern.finditer(text or ""):
        value = m.group(0)
        if not value or not value.strip():
            continue
        out.append({"type": kind, "text": value, "start": m.start(), "end": m.end(),
                    "normalized": value.strip()})
    return out


def analyze(claim):
    text = str(claim or "")
    findings = []
    findings += _find(TIME, text, "time")
    findings += _find(QUANTITY, text, "quantity")
    findings += _find(NEGATION, text, "negation")
    findings += _find(CONDITION, text, "condition")
    findings += _find(EXCEPTION, text, "exception")
    findings += _find(SCOPE, text, "scope")
    # de-duplicate exact same span/type
    seen = set()
    unique = []
    for item in findings:
        key = (item["type"], item["start"], item["end"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    unique.sort(key=lambda x: (x["start"], x["end"], x["type"]))
    types = {}
    for item in unique:
        types[item["type"]] = types.get(item["type"], 0) + 1
    return {"schema": "yuejian.qualifier_report.v1", "status": "RULE_BASED",
            "claim": text, "n": len(unique), "types": types, "items": unique,
            "method": "deterministic_regex_v1", "limitations": ["rule coverage is finite and language-specific"]}
