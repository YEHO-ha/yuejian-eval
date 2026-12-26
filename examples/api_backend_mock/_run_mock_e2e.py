# -*- coding: utf-8 -*-
"""Real-HTTP E2E for tools/api_backend.py against a localhost OpenAI-compatible mock.

Proves the multi-API adapter works over a REAL socket round-trip (not --dry-run), including:
  - normal supports / refutes / insufficient mapping,
  - a persistent 500 -> retry-then-error (failure is never a result),
  - an unparsable answer -> unparsable_label error.
Runs from an isolated wheel install. No external egress: the mock binds 127.0.0.1 only.
"""
import io, json, os, sys, threading, contextlib
E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
sys.path.insert(0, E)
import mock_server
from yuejian_tools import api_backend as ab

rows = [json.loads(l) for l in io.open("rows.jsonl", encoding="utf-8") if l.strip()]
srv, port = mock_server.serve()
th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()

os.environ["MOCK_API_KEY"] = "dummy-not-a-real-secret"
os.environ["G_REMOTE"] = "1"   # authorize egress; target is localhost mock only
cfg = {"base_url": "http://127.0.0.1:%d/v1/chat/completions" % port,
       "model": "mock-1", "api_key_env": "MOCK_API_KEY", "temperature": 0.0, "max_tokens": 16,
       "labels": ["supports", "refutes", "insufficient"], "timeout": 10, "retries": 1}

buf = []
def emit(s=""): buf.append(s)

# 1) dry-run: renders requests, no network
dr = ab.predict(rows, cfg, dry_run=True)
emit("dry_run rows=%d (no network touched)" % len(dr))

# 2) REAL network via localhost mock
res = ab.predict(rows, cfg, dry_run=False, sleep=lambda s: None)  # skip real backoff sleep in demo
srv.shutdown()
summ = ab.summarize(res)
for r in res:
    emit("id=%-2s ok=%-5s label=%-10s error=%s" % (r["id"], r["ok"], r["label"], r["error"]))
emit("")
emit("SUMMARY " + json.dumps(summ, ensure_ascii=False))
with io.open("preds.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for r in res:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
import yuejian_eval
emit("")
emit("python %s | yuejian_eval %s | real HTTP round-trip to 127.0.0.1:%d" % (sys.version.split()[0], yuejian_eval.__version__, port))
io.open("run_api_e2e.log", "w", encoding="utf-8", newline="\n").write("\n".join(buf) + "\n")
print("\n".join(buf))
