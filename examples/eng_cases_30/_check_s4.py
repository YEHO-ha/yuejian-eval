# -*- coding: utf-8 -*-
"""S4 完整性校验器（独立复核，不依赖 _run 的中间对象，只读产物）。
校验：30 例/唯一 id/语种覆盖/类别覆盖/状态分母=30/失败必带 reason(无静默失败)/
span 偏移可回原文且 ok 命中、rejected_span 确实不命中/报告含全部 id/无外链网络资源。
任一不通过 -> 退出码 1。"""
import io, json, re, sys, os

E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
REQUIRED = ["clean_supports", "refutes_span", "insufficient", "no_retrieval", "multi_claim",
            "negation", "conditional", "time", "quantity", "attribution", "long_truncation",
            "unknown_span", "illegal_output", "backend_failure"]
KNOWN = {"ok", "abstain", "rejected_span", "rejected_illegal", "failed_backend"}
errs = []

def load(name):
    return json.load(io.open(name, encoding="utf-8"))

cases = [json.loads(l) for l in io.open("cases.jsonl", encoding="utf-8").read().splitlines() if l.strip()]
rep = load("report.json")
audit = load("audit.json")
html = io.open("report.html", encoding="utf-8").read()

# 1. case integrity
if len(cases) != 30: errs.append("cases!=30: %d" % len(cases))
ids = [c["id"] for c in cases]
if len(set(ids)) != len(ids): errs.append("duplicate ids")
by_id = {c["id"]: c for c in cases}
langs = set(c["lang"] for c in cases)
if not {"zh", "yue", "en"}.issubset(langs): errs.append("lang coverage missing: %s" % langs)
cats = set(c["category"] for c in cases)
for rc in REQUIRED:
    if rc not in cats: errs.append("missing category: %s" % rc)
for c in cases:
    if c.get("license") != "self-authored-demo": errs.append("bad license %s" % c["id"])

# 2. report structure
res = rep["results"]
if rep["n_cases"] != 30 or len(res) != 30: errs.append("report n mismatch")
sc = rep["status_counts"]
if sum(sc.values()) != 30: errs.append("status_counts sum != 30")
if rep["succeeded"] + rep["failed"] != 30: errs.append("succeeded+failed != 30")
sumok = sum(1 for r in res if r["status"] == "ok")
sumab = sum(1 for r in res if r["status"] == "abstain")
if sumok != sc.get("ok", 0) or sumab != sc.get("abstain", 0): errs.append("ok/abstain recount mismatch")

# 3. per-case: status known, failures have reason, span offsets resolvable
n_ok_span = 0; n_rej_span = 0
for r in res:
    cid = r["id"]
    if cid not in by_id: errs.append("result id not in cases: %s" % cid); continue
    if r["status"] not in KNOWN: errs.append("unknown status %s" % r["status"])
    ev = by_id[cid]["evidence"]
    if r["status"] not in ("ok", "abstain"):
        if not r.get("reason"): errs.append("SILENT FAILURE: %s status=%s no reason" % (cid, r["status"]))
    if r["status"] == "ok" and r.get("span") is not None:
        a, b = r["span"]; tok = r.get("span_text")
        if not (0 <= a < b <= len(ev)): errs.append("ok span out of range %s [%d,%d] len=%d" % (cid, a, b, len(ev)))
        elif ev[a:b] != tok: errs.append("ok span text mismatch %s: ev[%d:%d]=%r != %r" % (cid, a, b, ev[a:b], tok))
        else: n_ok_span += 1
    if r["status"] == "rejected_span":
        n_rej_span += 1
        a, b = r["span"]; tok = r.get("span_text")
        # rejected span must genuinely NOT resolve to token at that offset (guard really caught it)
        resolved = (0 <= a < b <= len(ev)) and ev[a:b] == tok
        if resolved: errs.append("rejected_span actually resolved (guard failed) %s" % cid)

# 4. report.html: contains all ids, no external network resources / scripts
for cid in ids:
    if cid not in html: errs.append("html missing id %s" % cid)
if re.search(r'(src|href)\s*=\s*"https?://', html, re.I):
    errs.append("html has external network resource (src/href http)")
if re.search(r'@import\s+url\(\s*["\']?https?://', html, re.I):
    errs.append("html has external @import")
if "<script" in html.lower(): errs.append("html has <script> (should be none)")

print(json.dumps({"cases": len(cases), "langs": sorted(langs), "cats": len(cats),
                  "status_counts": sc, "succeeded": rep["succeeded"], "failed": rep["failed"],
                  "ok_spans_validated": n_ok_span, "rejected_spans": n_rej_span,
                  "audit_verdict": audit.get("verdict")}, ensure_ascii=False, indent=2))
if errs:
    print("CHECK_FAIL: %d issue(s)" % len(errs))
    for e in errs: print("  -", e)
    sys.exit(1)
print("CHECK_PASS: 30 cases, coverage ok, no silent failure, offsets resolvable, report clean")
