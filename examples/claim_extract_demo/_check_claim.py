# -*- coding: utf-8 -*-
"""独立校验 claim 抽取偏移完整性：每个 claim 必须是其 passage 的**精确子串**，
offset 严格 0<=start<end<=len(passage) 且 passage[start:end]==claim；id 唯一；lang 覆盖 zh/en/yue；
报告含全部 id、无 <script>、无外链。任一不通过 -> exit 1。"""
import io, json, re, sys, os
E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
claims = [json.loads(l) for l in io.open("claims.jsonl", encoding="utf-8").read().splitlines() if l.strip()]
passages = {json.loads(l)["id"]: json.loads(l) for l in io.open("passages.jsonl", encoding="utf-8").read().splitlines() if l.strip()}
html = io.open("report.html", encoding="utf-8").read()
errs = []
if len(claims) < 3: errs.append("too few claims: %d" % len(claims))
ids = [c["id"] for c in claims]
if len(set(ids)) != len(ids): errs.append("duplicate ids")
langs = set(c["lang"] for c in claims)
if not {"zh", "en", "yue"}.issubset(langs): errs.append("lang coverage missing: %s" % langs)
for c in claims:
    p = passages.get(c["id"])
    if p is None: errs.append("claim id %s has no passage" % c["id"]); continue
    t = p["passage"]; a, b = c["claim_start"], c["claim_end"]; cl = c["claim"]
    if not (0 <= a < b <= len(t)): errs.append("%s offset out of range [%d,%d] len=%d" % (c["id"], a, b, len(t)))
    elif t[a:b] != cl: errs.append("%s claim != passage[start:end]" % c["id"])
    if not str(cl).strip(): errs.append("%s empty claim" % c["id"])
    if c["id"] not in html: errs.append("html missing id %s" % c["id"])
if "<script" in html.lower(): errs.append("html has <script>")
if re.search(r'(src|href)\s*=\s*["\']https?://', html, re.I): errs.append("html external network resource")
print(json.dumps({"claims": len(claims), "langs": sorted(langs),
                  "offset_verified": sum(1 for c in claims if passages.get(c["id"]) and passages[c["id"]]["passage"][c["claim_start"]:c["claim_end"]] == c["claim"])},
                 ensure_ascii=False, indent=2))
if errs:
    print("CHECK_FAIL: %d" % len(errs))
    for e in errs: print("  -", e)
    sys.exit(1)
print("CHECK_PASS: every claim is an exact substring of its passage at [start,end); offsets verified; report clean")
