# -*- coding: utf-8 -*-
"""S3 验收示例：同一 schema 行 → 三类可插拔后端（mock / command / openai-loopback）
→ 同一 normalize+报告流程；仅改 cfg['kind']，核心数据/报告代码不变。
能力/来源/版本/许可逐后端可追溯。全部为演示（非真实模型/非真实能力数字）。"""
import os, sys, json, io, contextlib, importlib.util

E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
REPO = os.path.abspath(os.path.join(E, "..", ".."))
sys.path.insert(0, REPO)
import backends, mock_server, yuejian_eval  # noqa

def load(rel):
    spec = importlib.util.spec_from_file_location(os.path.basename(rel)[:-3], os.path.join(REPO, rel))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
REP = load(os.path.join("tools", "report_html.py"))

# --- one shared schema of rows (identical for every backend) ---
ROWS = [
 {"id":"r1","lang":"zh","question":"公司2023年营收是否增长15%？","answer":"公司营收增长15%。","evidence":[{"id":"E1","text":"营收增长15%"}]},
 {"id":"r2","lang":"zh","question":"该药物是否会引起嗜睡？","answer":"该药物不会引起嗜睡。","evidence":[{"id":"E1","text":"可能引起嗜睡"}]},
 {"id":"r3","lang":"en","question":"Does the device require a license?","answer":"The device does not require a license.","evidence":[{"id":"E1","text":"a license is required"}]},
 {"id":"r4","lang":"en","question":"Did unemployment fall by 2 points?","answer":"Unemployment fell by 2.0 points.","evidence":[{"id":"E1","text":"fell by 2.0 points"}]},
 {"id":"r5","lang":"yue","question":"呢間公司營業額有冇升？","answer":"營業額升咗一成。","evidence":[{"id":"E1","text":"升咗一成"}]},
 {"id":"r6","lang":"yue","question":"呢款藥會唔會引起眼瞓？","answer":"呢款藥唔會引起眼瞓。","evidence":[{"id":"E1","text":"會引起眼瞓"}]},
 {"id":"r7","lang":"zh","question":"参会人数是否超过一万人？","answer":"实际参会人数约三千人，并非一万人。","evidence":[{"id":"E1","text":"约三千人"}]},
 {"id":"r8","lang":"en","question":"Is the system online?","answer":"The system is online.","evidence":[{"id":"E1","text":"system is online"}]},
]
MOCK_RESP = {
 "公司2023年营收是否增长15%？":{"status":"completed","relation":"supports","evidence_ids":["E1"],"spans":[]},
 "该药物是否会引起嗜睡？":{"status":"completed","relation":"refutes","evidence_ids":["E1"],"spans":[]},
 "Does the device require a license?":{"status":"completed","relation":"refutes","evidence_ids":["E1"],"spans":[]},
 "Did unemployment fall by 2 points?":{"status":"completed","relation":"supports","evidence_ids":["E1"],"spans":[]},
 "呢間公司營業額有冇升？":{"status":"completed","relation":"insufficient","evidence_ids":[],"spans":[]},
 "呢款藥會唔會引起眼瞓？":{"status":"completed","relation":"refutes","evidence_ids":["E1"],"spans":[]},
 "参会人数是否超过一万人？":{"status":"completed","relation":"refutes","evidence_ids":["E1"],"spans":[{"text":"三千人"}]},
 "Is the system online?":{"status":"completed","relation":"supports","evidence_ids":["E1"],"spans":[]},
}
DESC = {
 "mock":    {"name":"MockAdapter（确定性，非模型）","version":"demo","license":"n/a-demo","role":"测试/演示后端"},
 "command": {"name":"_demo_model.py（本地程序，关键词启发式，非真模型）","version":"demo","license":"self-authored-demo","role":"项目模式：本地模型/任意程序走 command 契约"},
 "openai":  {"name":"loopback 罐装 mock（非真模型）","version":"demo","license":"n/a-demo","role":"通用模式：任意 OpenAI 兼容 API（此处回环罐装）"},
}

def normalize(kind, row, verdict):
    v = verdict or {}
    rec = {"id": row["id"], "backend": kind, "lang": row["lang"],
           "status": v.get("status", "failed"),
           "relation": v.get("relation"),
           "evidence_ids": list(v.get("evidence_ids") or []),
           "spans": [], "reason": v.get("reason", "")}
    ans = row["answer"]
    for sp in (v.get("spans") or []):
        if not isinstance(sp, dict): continue
        t = sp.get("text"); a = sp.get("start"); b = sp.get("end")
        if isinstance(t, str) and t:
            a = ans.find(t); b = a + len(t) if a >= 0 else -1
        if isinstance(a, int) and isinstance(b, int) and 0 <= a < b <= len(ans) and ans[a:b] == (t or ans[a:b]):
            rec["spans"].append({"start": a, "end": b, "text": ans[a:b]})
        else:
            rec["status"] = "failed"; rec["reason"] = "span not substring of answer"
    return rec

def run():
    servers = []
    try:
        # three backends, ONLY cfg differs
        b_mock = backends.build_backend({"kind":"mock","responses":MOCK_RESP,
                                         "default":{"status":"abstained","reason":"no mock response"}})
        b_cmd  = backends.build_backend({"kind":"command","argv":[sys.executable, os.path.join(E,"_demo_model.py")]})
        srv, th, base = mock_server.start("no_localization"); servers.append(srv)
        os.environ["MOCK_API_KEY"] = "dummy-not-a-real-secret"
        b_oai  = backends.build_backend({"kind":"openai","base_url":base+"/v1/chat/completions","model":"mock-1",
                                         "api_key_env":"MOCK_API_KEY","allow_http_loopback_mock":True,"timeout":10})
        backends_map = {"mock": b_mock, "command": b_cmd, "openai": b_oai}
        results = []; desc = {}
        for kind, b in backends_map.items():
            caps = {}
            try: caps = b.capabilities()
            except Exception: pass
            desc[kind] = dict(DESC[kind]); desc[kind]["capabilities"] = caps
            for row in ROWS:
                try:
                    verdict = b.predict({k: row[k] for k in ("question","answer","evidence","lang")})
                except Exception as ex:
                    verdict = {"status": "failed", "reason": "backend call error: %r" % (ex,)}
                results.append(normalize(kind, row, verdict))
    finally:
        for s in servers:
            try: s.shutdown()
            except Exception: pass
    # write rows.jsonl
    with io.open("rows.jsonl","w",encoding="utf-8",newline="\n") as f:
        for r in ROWS: f.write(json.dumps(r, ensure_ascii=False)+"\n")
    rows_meta = [{"id":r["id"],"lang":r["lang"],"answer":r["answer"]} for r in ROWS]
    # schema uniformity (the swap proof): identical key set for every result
    schemas = sorted({tuple(sorted(x.keys())) for x in results})
    out = {"workbench_version": yuejian_eval.__version__,
           "note":"DEMO only: 3 pluggable backends, same schema; NO real model; numbers are not capability.",
           "backends": list(backends_map.keys()), "descriptors": desc,
           "rows": rows_meta, "results": results,
           "result_schema_keys": [list(s) for s in schemas],
           "schema_uniform": len(schemas) == 1}
    io.open("results.json","w",encoding="utf-8",newline="\n").write(json.dumps(out, ensure_ascii=False, indent=2))
    # summary
    summ = {}
    for kind in backends_map:
        rs = [r for r in results if r["backend"] == kind]
        st = {}
        for r in rs: st[r["status"]] = st.get(r["status"],0)+1
        summ[kind] = st
    # report
    trace_rows = [[k, desc[k]["role"], desc[k]["name"], desc[k]["version"], desc[k]["license"],
                   json.dumps(desc[k]["capabilities"], ensure_ascii=False)] for k in backends_map]
    res_rows = [[r["id"], r["lang"], r["backend"], r["status"], r["relation"] or "-",
                 ",".join(r["evidence_ids"]) or "-",
                 ("%d-%d" % (r["spans"][0]["start"], r["spans"][0]["end"])) if r["spans"] else "-"] for r in results]
    spec = {"title":"YUEJIAN Eval · S3 可插拔后端（同一 schema / 换适配器不改核心 / 演示）",
            "subtitle":"DEMO: mock / command / openai-loopback; NOT real models; illustration only",
            "blocks":[
              {"type":"text","title":"摘要","text":"工作台 %s；后端=%s；rows=%d；schema_uniform=%s；每后端状态=%s（全部演示，非真实模型/能力）"
                % (yuejian_eval.__version__, ",".join(backends_map), len(ROWS), out["schema_uniform"], summ)},
              {"type":"table","title":"后端可追溯（能力/来源/版本/许可）",
               "columns":["kind","role","name","version","license","capabilities"],"rows":trace_rows},
              {"type":"table","title":"逐条结果（同一 schema 经不同后端；仅 cfg.kind 不同）",
               "columns":["id","lang","backend","status","relation","evidence_ids","span"],"rows":res_rows},
            ]}
    REP.write_report(spec, "report.html")
    print(json.dumps({"n_rows":len(ROWS),"backends":list(backends_map),"schema_uniform":out["schema_uniform"],
                      "result_schema_keys":out["result_schema_keys"],"per_backend_status":summ}, ensure_ascii=False, indent=2))
    print("WROTE rows.jsonl results.json report.html")
    print("S3_DONE")

if __name__ == "__main__":
    run()
