# -*- coding: utf-8 -*-
"""S4.1 步骤演示：长原文 → 抽取候选 claim + 字符偏移（离线、确定性启发式，非 ML）。
边界：这是**流程与偏移完整性**演示，抽取质量不代表真实能力；文本自撰合成，非金标。
下游（证据检索/三态/span）见 eng_cases_30；本示例聚焦第一步 claim+offset。"""
import io, os, json, importlib.util

E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
REPO = os.path.abspath(os.path.join(E, "..", ".."))

def load(rel):
    spec = importlib.util.spec_from_file_location(os.path.basename(rel)[:-3], os.path.join(REPO, rel))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
REP = load(os.path.join("tools", "report_html.py"))
try:
    import yuejian_eval
    VER = yuejian_eval.__version__
except Exception:
    VER = "unknown"

PASSAGES = [
 ("p1","zh","近日，记者走访了多个地区了解情况。据当地统计部门通报，该市2023年地区生产总值同比增长6.8%。有分析人士认为，未来仍面临一定挑战。"),
 ("p2","en","The weather was mild across the region. According to the filing, the company's revenue grew 12 percent last year. Analysts remain cautious about the outlook."),
 ("p3","yue","今日天氣唔錯，適合外出。主辦方公布，活動參加人數大約二千人。詳細安排稍後再公布。"),
 ("p4","zh","会议在上午顺利举行。公告显示，该项目总投资约50亿元，预计明年完工。与会者人数众多。"),
 ("p5","en","Nothing notable happened that morning. The report states the bridge is 6.8 km long, not 10 km as claimed. Further details follow below."),
 ("p6","zh","工作人员已到场。检测报告显示，该批次产品合格率为98.5%，符合相关标准。后续将按程序公示。"),
]
CUE = ("公布","显示","通报","报道","指出","报告","数据","according","report","filing","states","shows","data")
UNIT = ("%","％","亿元","万元","元","人","公里","km","percent","million","billion","百分点","倍")

def split_sentences(t):
    out = []; start = 0; i = 0; n = len(t)
    while i < n:
        ch = t[i]
        boundary = False
        if ch in "。！？!?\n":
            boundary = True
        elif ch == "." and (i + 1 >= n or t[i + 1] in " \n") and (i == 0 or not t[i - 1].isdigit()):
            boundary = True
        if boundary:
            seg = t[start:i + 1]
            if seg.strip(): out.append((start, i + 1, seg))
            start = i + 1
        i += 1
    if start < n and t[start:].strip(): out.append((start, n, t[start:]))
    return out

def score(seg):
    s = 0; low = seg.lower()
    if ("%" in seg) or ("％" in seg) or ("percent" in low) or ("百分点" in seg): s += 3
    if any(c in seg for c in CUE) or any(k in low for k in ("according", "report", "filing", "states", "shows", "data")): s += 2
    if any(u in low for u in UNIT): s += 2
    if any(c.isdigit() for c in seg): s += 1
    return s

def extract(passage):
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
    a2 = a + lead; b2 = a2 + len(claim)
    return {"claim": claim, "claim_start": a2, "claim_end": b2, "method": "heuristic:digit/pct/cue/unit", "n_sentences": len(sents)}

def main():
    claims = []; recs = []
    for pid, lang, passage in PASSAGES:
        r = extract(passage)
        rec = {"id": pid, "lang": lang, "passage_len": len(passage),
               "claim": r["claim"], "claim_start": r["claim_start"], "claim_end": r["claim_end"],
               "method": r["method"], "n_sentences": r["n_sentences"],
               "offset_ok": passage[r["claim_start"]:r["claim_end"]] == r["claim"]}
        recs.append(rec); claims.append(rec)
    io.open("claims.jsonl", "w", encoding="utf-8", newline="\n").write("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in claims))
    io.open("passages.jsonl", "w", encoding="utf-8", newline="\n").write("".join(
        json.dumps({"id": pid, "lang": lang, "passage": passage}, ensure_ascii=False) + "\n" for pid, lang, passage in PASSAGES))
    rows = [[c["id"], c["lang"], c["claim"][:40], c["claim_start"], c["claim_end"], "OK" if c["offset_ok"] else "FAIL"] for c in recs]
    spec = {"title": "YUEJIAN Eval · S4.1 claim 抽取 + 字符偏移（演示，启发式非ML）",
            "subtitle": "DEMO only: deterministic heuristic extraction; offsets verified against source; NOT real capability",
            "blocks": [
              {"type": "text", "title": "摘要",
               "text": "工作台 %s；passages=%d；lang=%s；抽取方法=确定性启发式（非ML）；offset 校验由 _check_claim.py 独立复核。仅演示『原文→claim+偏移』环节与偏移完整性，不代表真实抽取质量。" % (VER, len(recs), sorted(set(c["lang"] for c in recs)))},
              {"type": "table", "title": "抽取结果（claim 为其所在原文的精确子串，[start,end)）",
               "columns": ["id", "lang", "claim(截断)", "start", "end", "offset"], "rows": rows},
            ]}
    REP.write_report(spec, "report.html")
    okn = sum(1 for c in recs if c["offset_ok"])
    print(json.dumps({"n": len(recs), "offset_ok": okn, "langs": sorted(set(c["lang"] for c in recs)),
                      "sample": [{"id": c["id"], "claim": c["claim"], "span": [c["claim_start"], c["claim_end"]]} for c in recs]}, ensure_ascii=False, indent=2))
    print("WROTE claims.jsonl report.html")
    print("CLAIM_DONE")

if __name__ == "__main__":
    main()
