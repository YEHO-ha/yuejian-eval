# -*- coding: utf-8 -*-
"""独立校验 S4.2 多claim+检索示例：① 每段确实拆出多个claim；② claim偏移精确回指原文子串；
③ 每个claim检索top-1命中设计期望证据且分数降序；④ 报告干净。任一不通过 exit 1。"""
import io, json, re, sys, os
E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
runs = json.load(io.open("runs.json", encoding="utf-8"))
passages = {json.loads(l)["id"]: json.loads(l) for l in io.open("passages.jsonl", encoding="utf-8").read().splitlines() if l.strip()}
gold = runs["gold_token"]
html = io.open("report.html", encoding="utf-8").read()
errs = []; total = 0; multi_ok = 0; off_ok = 0; ret_ok = 0

for p in runs["passages"]:
    total += p["n_claims"]
    if p["n_claims"] >= 2: multi_ok += 1
    else: errs.append("passage %s claims=%d (<2)" % (p["id"], p["n_claims"]))
    src = passages[p["id"]]["passage"]
    if len(p["claims"]) != p["n_claims"]:
        errs.append("passage %s n_claims mismatch" % p["id"])
    for c in p["claims"]:
        if src[c["start"]:c["end"]] != c["claim"]:
            errs.append("offest bad: %r vs %r" % (src[c["start"]:c["end"]], c["claim"]))
        else:
            off_ok += 1
        exp = None
        for tok, doc in gold.items():
            if tok in c["claim"]: exp = doc; break
        top1 = c["retrieved"][0]
        scores = [r["score"] for r in c["retrieved"]]
        if exp is None:
            errs.append("no gold token for claim %r" % c["claim"])
        elif top1["doc_id"] != exp:
            errs.append("retrieval miss: claim %r top1=%s expected=%s" % (c["claim"][:20], top1["doc_id"], exp))
        else:
            ret_ok += 1
        if scores != sorted(scores, reverse=True):
            errs.append("scores not desc for claim %r" % c["claim"][:20])

if "<script" in html.lower(): errs.append("html has <script>")
if not re.search(r"passage|claim", html): errs.append("html missing table")

print(json.dumps({"passages": len(runs["passages"]), "total_claims": total,
                  "multi_claim_passages": multi_ok, "offsets_exact": off_ok, "retrieval_top1_hit": ret_ok}, ensure_ascii=False, indent=2))
if errs:
    print("CHECK_FAIL: %d" % len(errs))
    for e in errs: print("  -", e)
    sys.exit(1)
print("CHECK_PASS: %d passages all multi-claim(>=2), %d/%d offsets exact, %d/%d retrieval top-1 hit, report clean" % (len(runs["passages"]), off_ok, total, ret_ok, total))
