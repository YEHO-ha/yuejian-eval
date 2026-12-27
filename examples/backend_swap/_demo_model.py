# -*- coding: utf-8 -*-
"""DEMO local program speaking the backends 'command' contract (JSON stdin -> JSON verdict stdout).
NOT a real model: a transparent keyword heuristic only, to demonstrate the adapter interface.
Contract: read one inference sample {question,answer,evidence,lang,task}; print ONE JSON verdict
{status,relation,evidence_ids,spans,reason} with relation in supports|refutes|insufficient."""
import sys, json

def main():
    try:
        sample = json.load(sys.stdin)
    except Exception as e:
        print(json.dumps({"status": "failed", "reason": "bad input: %r" % (e,), "spans": []})); return
    ans = sample.get("answer") or ""
    ev = [e for e in (sample.get("evidence") or []) if isinstance(e, dict)]
    ids = [e.get("id") for e in ev if e.get("id")]
    neg = any(k in ans for k in ("不", "未", "并非", "没有", "唔", "does not", "not ", "no "))
    if not ev:
        verdict = {"status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": [], "reason": "no evidence"}
    elif neg:
        verdict = {"status": "completed", "relation": "refutes", "evidence_ids": ids[:1], "spans": [], "reason": "negation cue"}
    else:
        verdict = {"status": "completed", "relation": "supports", "evidence_ids": ids[:1], "spans": [], "reason": "plain"}
    print(json.dumps(verdict, ensure_ascii=False))

if __name__ == "__main__":
    main()
