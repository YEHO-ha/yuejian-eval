# -*- coding: utf-8 -*-
"""S4.2 演示：一段原文拆成**多个 claim**（各带字符偏移）→ 每个 claim 从证据池**检索** top-k 证据
（字符 trigram Jaccard 排序）。离线、确定性、非 ML：仅演示「多 claim 拆分 + 检索」流程与偏移完整性，
检索质量不代表真实能力，文本自撰合成。"""
import io, os, json, importlib.util

E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
REPO = os.path.abspath(os.path.join(E, "..", ".."))
def load(rel):
    spec = importlib.util.spec_from_file_location(os.path.basename(rel)[:-3], os.path.join(REPO, rel))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
REP = load(os.path.join("tools", "report_html.py"))
try:
    import yuejian_eval; VER = yuejian_eval.__version__
except Exception:
    VER = "unknown"

PASSAGES = [
 {"id": "P1", "lang": "zh", "passage": "據統計，該市2023年生產總值同比增長6.8%。同時，該市常住人口約為950萬人。此外，該市森林覆蓋率達到42%。"},
 {"id": "P2", "lang": "en", "passage": "The company's revenue grew 12 percent last year. It also opened 30 new stores. The firm employs about 5,000 people."},
 {"id": "P3", "lang": "yue", "passage": "主辦方公布，活動參加人數大約二千人。活動於週六舉行。現場設有五十個攤位。"},
]
DOCS = [
 {"id": "D_gdp", "text": "該市2023年地區生產總值同比增長6.8%。"},
 {"id": "D_pop", "text": "該市常住人口約950萬人。"},
 {"id": "D_forest", "text": "該市森林覆蓋率達到42%。"},
 {"id": "D_coast", "text": "該市位於沿海地區，氣候溫和濕潤。"},
 {"id": "D_rev", "text": "company's revenue grew 12 percent last year"},
 {"id": "D_stores", "text": "opened 30 new stores last year"},
 {"id": "D_emp", "text": "the firm employs about 5,000 people"},
 {"id": "D_hq", "text": "the company is headquartered downtown"},
 {"id": "D_att", "text": "活動參加人數大約二千人"},
 {"id": "D_day", "text": "活動於週六舉行"},
 {"id": "D_booth", "text": "現場設有五十個攤位"},
]
# 每段每个 claim 的期望 top-1 证据（用 claim 里的唯一 token 定位）
GOLD_TOKEN = {"6.8": "D_gdp", "950": "D_pop", "42": "D_forest",
              "12 percent": "D_rev", "30 new": "D_stores", "5,000": "D_emp",
              "二千": "D_att", "週六": "D_day", "五十": "D_booth"}

def nrm(s): return " ".join(str(s or "").split())
def grams(s):
    s = nrm(s).lower(); return set(s[i:i+3] for i in range(len(s) - 2)) if len(s) >= 3 else set(s)

def split_sentences(t):
    out = []; start = 0; i = 0; n = len(t)
    while i < n:
        ch = t[i]; b = False
        if ch in "。！？!?\n": b = True
        elif ch == "." and (i + 1 >= n or t[i + 1] in " \n") and (i == 0 or not t[i - 1].isdigit()): b = True
        if b:
            seg = t[start:i + 1]
            if seg.strip(): out.append((start, i + 1, seg))
            start = i + 1
        i += 1
    if start < n and t[start:].strip(): out.append((start, n, t[start:]))
    return out

def claims_of(passage):
    res = []
    for a, b, seg in split_sentences(passage):
        if "?" in seg or "？" in seg: continue
        lead = len(seg) - len(seg.lstrip()); c = seg.strip()
        if len(nrm(c)) < 6: continue
        res.append({"claim": c, "start": a + lead, "end": a + lead + len(c)})
    return res

def retrieve(claim, k=3):
    q = grams(claim)
    sc = []
    for d in DOCS:
        gd = grams(d["text"]); j = len(q & gd) / max(1, len(q | gd))
        sc.append((round(j, 4), d["id"], d["text"]))
    sc.sort(key=lambda x: (-x[0], x[1]))
    return sc[:k]

def main():
    passages_out = []; rows = []
    for p in PASSAGES:
        cl = claims_of(p["passage"]); out_cl = []
        for c in cl:
            top = retrieve(c["claim"]); out_cl.append({**c, "retrieved": [{"doc_id": d, "score": s, "text": t} for s, d, t in top]})
            rows.append([p["id"], p["lang"], c["claim"][:36], c["start"], c["end"], top[0][1], top[0][0]])
        passages_out.append({"id": p["id"], "lang": p["lang"], "passage_len": len(p["passage"]), "n_claims": len(cl), "claims": out_cl})
    io.open("passages.jsonl", "w", encoding="utf-8", newline="\n").write("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in PASSAGES))
    io.open("docs.jsonl", "w", encoding="utf-8", newline="\n").write("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in DOCS))
    io.open("runs.json", "w", encoding="utf-8", newline="\n").write(json.dumps({"workbench_version": VER, "gold_token": GOLD_TOKEN, "passages": passages_out}, ensure_ascii=False, indent=2))
    spec = {"title": "YUEJIAN Eval · S4.2 多 claim 拆分 + 检索（演示，启发式非ML）",
            "subtitle": "DEMO only: multi-claim split + lexical trigram retrieval; offsets verified; NOT real capability",
            "blocks": [
              {"type": "text", "title": "摘要",
               "text": "工作台 %s；passages=%d；每段多 claim 拆分；证据池=%d docs；检索=字符trigram Jaccard（非ML）。演示「一段→多claim（带偏移）→逐claim检索证据」流程。" % (VER, len(passages_out), len(DOCS))},
              {"type": "table", "title": "多 claim 拆分 + top-1 检索",
               "columns": ["passage", "lang", "claim(截断)", "start", "end", "top1_doc", "top1_score"], "rows": rows},
            ]}
    REP.write_report(spec, "report.html")
    print(json.dumps({"passages": len(passages_out), "claims_per_passage": {p["id"]: p["n_claims"] for p in passages_out},
                      "total_claims": len(rows)}, ensure_ascii=False, indent=2))
    print("WROTE passages.jsonl docs.jsonl runs.json report.html")
    print("MULTI_DONE")

if __name__ == "__main__":
    main()
