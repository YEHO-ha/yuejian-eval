# -*- coding: utf-8 -*-
"""Software P0 increment: REAL char-highlight (span localization) via packaged span_backend.
HFCharSpanBackend (token-classification ModernBert) -> real spans on answer text -> highlight HTML.
Uses existing tool span_backend (no new CLI). Chinese CFEVER refutes/supports cases.
"""
import json, os, time, statistics, html
import yuejian_tools
from span_backend import HFCharSpanBackend

OUT = "/tmp/yj_soft/SOFT_HL"
os.makedirs(OUT, exist_ok=True)
MODEL = "/data/audio/yehaochuan/v84work/l05_m1_span_reload"
PROMPT = os.path.join(os.path.dirname(yuejian_tools.__file__), "data", "span_w02", "prompt_qa_prompt_cn.txt")

cf = [json.loads(l) for l in open("/tmp/yj_soft/evalgen/cfever_nat_test.jsonl", encoding="utf-8")]
cases = []
for want in ("refutes", "supports"):
    got = 0
    for r in cf:
        if got >= 8: break
        if r.get("expected") == want:
            cases.append(dict(id=str(r["id"]), lang="zh", gold=r["expected"],
                              answer=r["claim"], evidence=[{"text": r["evidence"]}]))
            got += 1

bk = HFCharSpanBackend(MODEL, prompt_path=PROMPT, device="cuda", min_prob=0.5)
t0 = time.perf_counter()
rows = []; per = []
for c in cases:
    ts = time.perf_counter()
    res = bk.predict({"answer": c["answer"], "evidence": c["evidence"]})
    dt = time.perf_counter() - ts
    spans = res.get("spans", [])
    rows.append(dict(id=c["id"], gold=c["gold"], status=res.get("status"), spans=spans,
                     coverage=res.get("coverage"), positive_label=res.get("positive_label")))
    per.append(dict(id=c["id"], gold=c["gold"], status=res.get("status"),
                    n_spans=len(spans), cov=res.get("coverage"), sec=round(dt, 3),
                    span_text=[s.get("text") for s in spans]))
elapsed = time.perf_counter() - t0
open(os.path.join(OUT, "spans.jsonl"), "w", encoding="utf-8").write(
    "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")

# self-contained highlight HTML
def render(ans, spans):
    spans = sorted([s for s in spans if 0 <= s["start"] < s["end"] <= len(ans)], key=lambda s: s["start"])
    out = []; cur = 0
    for s in spans:
        if s["start"] < cur:  # skip overlap
            continue
        out.append(html.escape(ans[cur:s["start"]]))
        out.append('<mark title="p=%s">%s</mark>' % (s.get("prob"), html.escape(ans[s["start"]:s["end"]])))
        cur = s["end"]
    out.append(html.escape(ans[cur:]))
    return "".join(out)

parts = ["<!doctype html><meta charset=utf-8><title>字符高亮 E2E</title>",
         "<style>body{font-family:sans-serif;max-width:900px;margin:2rem auto}mark{background:#ffd54f}"
         ".c{border:1px solid #ddd;border-radius:8px;padding:12px;margin:12px 0}.m{color:#888;font-size:12px}</style>",
         "<h1>真实模型字符高亮（span 定位）E2E</h1>",
         "<p class=m>模型 %s · device=cuda · n=%d · %d spans 总</p>" % (os.path.basename(MODEL), len(rows), sum(len(r['spans']) for r in rows))]
for r, c in zip(rows, cases):
    parts.append('<div class=c><div class=m>id=%s · gold=%s · status=%s · coverage=%s · spans=%d</div><div>%s</div>'
                 % (r["id"], r["gold"], r["status"], r["coverage"], len(r["spans"]), render(c["answer"], r["spans"])))
    if r["spans"]:
        parts.append('<div class=m>高亮:' + " ; ".join("%s[%d:%d p=%s]" % (html.escape(str(s.get('text'))), s['start'], s['end'], s.get('prob')) for s in r['spans']) + "</div>")
    parts.append("</div>")
open(os.path.join(OUT, "highlight.html"), "w", encoding="utf-8").write("\n".join(parts))

status_dist = {}
for r in rows: status_dist[r["status"]] = status_dist.get(r["status"], 0) + 1
receipt = dict(
    task="Software P0 char-highlight real-span E2E (packaged span_backend + real token-cls model)",
    model=MODEL, device=bk.device, prompt=PROMPT, n=len(rows),
    status_dist=status_dist, total_spans=sum(len(r["spans"]) for r in rows),
    cases_with_span=sum(1 for r in rows if r["spans"]),
    elapsed_sec=round(elapsed, 2), mean_latency_sec=round(statistics.mean(p["sec"] for p in per), 3),
    per_case=per,
    note="real forward on GPU; spans validated answer[start:end]==text by tool; highlight.html self-contained. zh CFEVER cases; span model l05_m1_span_reload (2-class supported/hallucinated). Not a Cantonese-span capability claim.",
)
json.dump(receipt, open(os.path.join(OUT, "highlight_receipt.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({k: v for k, v in receipt.items() if k != "per_case"}, ensure_ascii=False, indent=2))
