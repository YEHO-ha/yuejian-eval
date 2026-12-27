# -*- coding: utf-8 -*-
"""独立校验数据审计工作台：① 数据集里植入了哪些缺陷（自行重算）；
② 软件审计工具确实检出了它们（读 audit.json）；③ 报告干净。
任一不通过 -> exit 1。证明审计工具对已知缺陷的有效性。"""
import io, json, re, sys, os, collections
E = os.path.dirname(os.path.abspath(__file__)); os.chdir(E)
out = json.load(io.open("audit.json", encoding="utf-8"))
train = [json.loads(l) for l in io.open("train.jsonl", encoding="utf-8").read().splitlines() if l.strip()]
html = io.open("report.html", encoding="utf-8").read()
errs = []

def nrm(s): return " ".join(str(s or "").split())

# ① 数据集植入缺陷（独立重算）
idc = collections.Counter(r.get("id") for r in train)
planted_dup_id = any(c > 1 for c in idc.values())
evc = collections.Counter(nrm(r.get("evidence")) for r in train if nrm(r.get("evidence")))
planted_dup_ev = any(c > 1 for c in evc.values())
planted_missing = any(not nrm(r.get("evidence")) for r in train)
lab = collections.Counter(r.get("label") for r in train)
planted_imbal = (max(lab.values()) / sum(lab.values())) > 0.7 if len(lab) >= 2 else False
NEG = ("不", "沒", "没", "無", "无", "未", "非")
def has_neg(s): return any(w in str(s) for w in NEG)
planted_neg = any(has_neg(r.get("claim")) != has_neg(r.get("evidence")) for r in train)

# ② 工具检出
a = out["audit"]; c = out["conflict"]; lk = out["leakage"]
checks = [
    ("dup_id detected", planted_dup_id and a["duplicate_id_count"] >= 1),
    ("near_dup detected", planted_dup_ev and a["near_duplicate_groups"] >= 1),
    ("missing_evidence detected", planted_missing and a["missing"].get("evidence", 0) >= 1),
    ("label_imbalanced detected", planted_imbal and a["imbalanced"] is True),
    ("negation_conflict detected", planted_neg and c["by_reason"].get("negation_polarity_opposite", 0) >= 1),
    ("leak_group detected", lk["group_across_splits"] >= 1),
    ("leak_content detected", lk["content_across_splits"] >= 1),
]
for name, ok in checks:
    if not ok: errs.append("NOT DETECTED: " + name)

# ③ 报告干净 + 覆盖关键数字
if "<script" in html.lower(): errs.append("html has <script>")
if re.search(r'(src|href)\s*=\s*["\']https?://', html, re.I): errs.append("html external network resource")
for needle in ("duplicate_id_count", "near_duplicate_groups", "group_across_splits", "conflict"):
    if needle not in html: errs.append("html missing section token %s" % needle)

print(json.dumps({"planted": {"dup_id": planted_dup_id, "dup_evidence": planted_dup_ev, "missing": planted_missing,
                              "imbalanced": planted_imbal, "negation": planted_neg},
                  "detected": {name: ok for name, ok in checks}}, ensure_ascii=False, indent=2))
if errs:
    print("CHECK_FAIL: %d" % len(errs))
    for e in errs: print("  -", e)
    sys.exit(1)
print("CHECK_PASS: all %d planted defects DETECTED by audit tools; report clean" % len(checks))
