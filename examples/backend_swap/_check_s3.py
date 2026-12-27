# -*- coding: utf-8 -*-
"""S3 验收独立校验器。读 results.json / report.html / rows.jsonl（不依赖 _run 中间对象）。
校验：3 类后端共存 + 每后端同 8 行同 id；**result schema 完全一致（换适配器不改核心 schema）**；
每后端可追溯(name/version/license/role/capabilities)；span 偏移可回原文；报告含全部 id 与后端、
无 <script>、无外链网络资源。任一不通过 -> exit 1。"""
import io, json, re, sys, os
E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
KNOWN = {"completed", "abstained", "partial", "failed"}
errs = []
out = json.load(io.open("results.json", encoding="utf-8"))
html = io.open("report.html", encoding="utf-8").read()
rows = {r["id"]: r for r in out["rows"]}
res = out["results"]

# 1. backends present + traceability
bk = out["backends"]
if sorted(bk) != ["command", "mock", "openai"]: errs.append("backends != {mock,command,openai}: %s" % bk)
for k in bk:
    d = out["descriptors"].get(k, {})
    for f in ("name", "version", "license", "role"):
        if not d.get(f): errs.append("descriptor %s missing %s" % (k, f))
    if not isinstance(d.get("capabilities"), dict): errs.append("capabilities %s not dict" % k)

# 2. same rows / same ids per backend
ids = list(rows.keys())
for k in bk:
    got = sorted(r["id"] for r in res if r["backend"] == k)
    if got != sorted(ids): errs.append("backend %s id set mismatch: %s" % (k, got))

# 3. schema uniformity (the swap proof)
if not out.get("schema_uniform"): errs.append("schema_uniform is False")
skeys = out["result_schema_keys"]
if len(skeys) != 1: errs.append("result schema not uniform: %s" % skeys)
need = {"id", "backend", "lang", "status", "relation", "evidence_ids", "spans", "reason"}
if skeys and set(skeys[0]) != need: errs.append("schema keys != expected: %s" % skeys[0])

# 4. status + span offsets resolvable
span_ok = 0
for r in res:
    if r["status"] not in KNOWN: errs.append("unknown status %s" % r["status"])
    ans = rows[r["id"]]["answer"]
    for sp in r["spans"]:
        a, b, t = sp["start"], sp["end"], sp["text"]
        if not (0 <= a < b <= len(ans)) or ans[a:b] != t:
            errs.append("span offset invalid %s: [%d,%d]=%r != %r" % (r["id"], a, b, ans[a:b] if a < len(ans) else "", t))
        else:
            span_ok += 1

# 5. report clean + covers all
for cid in ids:
    if cid not in html: errs.append("html missing id %s" % cid)
for k in bk:
    if k not in html: errs.append("html missing backend label %s" % k)
if "<script" in html.lower(): errs.append("html has <script>")
if re.search(r'(src|href)\s*=\s*["\']https?://', html, re.I): errs.append("html external network resource")

print(json.dumps({"backends": bk, "rows": len(ids), "results": len(res),
                  "schema_uniform": out.get("schema_uniform"), "schema_keys": out["result_schema_keys"],
                  "spans_validated": span_ok,
                  "per_backend": {k: sorted(set(r["status"] for r in res if r["backend"] == k)) for k in bk}},
                 ensure_ascii=False, indent=2))
if errs:
    print("CHECK_FAIL: %d" % len(errs))
    for e in errs: print("  -", e)
    sys.exit(1)
print("CHECK_PASS: 3 pluggable backends, same 8 rows/ids, ONE unified result schema, traceable, spans resolvable, report clean")
