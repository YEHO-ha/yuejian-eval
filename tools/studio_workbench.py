"""W04 Studio workbench - one self-contained, fully offline HTML file.

What it does (no server, no network, no upload):
  1. 概览   metrics for the built-in dataset and for anything you import
  2. 样本   per-sample cards: question / evidence / answer with **predicted span highlight**,
            gold-vs-pred relation chips, status, reason
  3. 压力   stress pairs: per-category accuracy, every pair listed with its probe prediction
  4. 对照   two prediction files side by side, filter "only differences"
  5. 导出   脱敏报告: metrics + ids/labels/offsets only (no question/answer/evidence text) + input SHA-256

CLI:
  python tools/studio_workbench.py build   [out.html]
  python tools/studio_workbench.py sanitize --samples S.jsonl --preds P.jsonl --out R.json
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from span_backend import char_span_prf  # noqa: E402

LABELS = ("supports", "refutes", "insufficient")


def _load_jsonl(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def relation_metrics(samples, preds):
    """Accuracy + macro F1 over gold relation (samples[k].reference.relation), completed predictions only."""
    n = len(samples)
    completed = unknown = failed = 0
    correct = 0
    known = 0
    per = {lab: {"tp": 0, "fp": 0, "fn": 0} for lab in LABELS}
    confusion = {g: {p: 0 for p in LABELS + ("missing",)} for g in LABELS + ("missing",)}
    for sid, row in samples.items():
        gold = (row.get("reference") or {}).get("relation", "missing")
        pr = preds.get(sid) or {}
        if not pr:
            pred = "missing"
            unknown += 1
        elif pr.get("status") != "completed":
            pred = "missing"
            failed += 1
        else:
            pred = pr.get("relation", "missing")
            completed += 1
        if gold in confusion and pred in confusion[gold]:
            confusion[gold][pred] += 1
        # KNOWN-ONLY scoring: a gold relation of 'missing'/unknown is not scoreable and is
        # excluded from accuracy and macro-F1 entirely (it must NOT be counted as a correct
        # "missing==missing"). A known-gold row that abstained/failed still counts as wrong.
        if gold not in LABELS:
            continue
        known += 1
        if pred == gold:
            correct += 1
        for lab in LABELS:
            if gold == lab and pred == lab:
                per[lab]["tp"] += 1
            elif gold == lab:
                per[lab]["fn"] += 1
            elif pred == lab:
                per[lab]["fp"] += 1
    f1s = []
    for lab in LABELS:
        tp, fp, fn = per[lab]["tp"], per[lab]["fp"], per[lab]["fn"]
        pr_ = tp / (tp + fp) if (tp + fp) else 0.0
        rc = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * pr_ * rc / (pr_ + rc) if (pr_ + rc) else 0.0
        per[lab].update(precision=round(pr_, 4), recall=round(rc, 4), f1=round(f1, 4))
        f1s.append(f1)
    return {"n": n, "completed": completed, "unknown": unknown, "failed": failed, "known": known,
            "accuracy": round(correct / known, 4) if known else None,
            "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else None,
            "per_class": per, "confusion": confusion}


def span_metrics_like_js(rows, preds):
    """Python mirror of the embedded-browser `spanMetrics`. Kept in lockstep with the JS so the
    Studio's Python-built metrics and its in-browser recompute cannot disagree; `test_studio_workbench`
    asserts this equals `span_backend.char_span_prf` field-for-field.

    W02 label semantics (mirrors char_span_prf exactly):
      - gold_spans absent/null -> gold_unknown: excluded from char P/R/F1 and from the clean FPR denominator;
      - gold_spans == []       -> explicit clean row; FPR denominator counts only clean rows actually SCORED
        (completed/partial), so failed/unknown clean rows no longer dilute the rate;
      - an invalid/`text`-mismatched span fails the whole row (status treated as failed), like char_span_prf.
    """
    tp = fp = fn = unknown = failed = partial = gold_unknown = 0
    clean = clean_scored = clean_fa = 0
    for r in rows:
        if "gold_spans" not in r or r.get("gold_spans") is None:
            gold_unknown += 1
            continue
        ans = r.get("answer") or ""
        gold = set()
        for se in (r.get("gold_spans") or []):
            gold.update(range(int(se[0]), int(se[1])))
        rec = preds.get(r.get("id"))
        pred = set()
        scored = False
        if not rec:
            unknown += 1
        elif rec.get("status") == "failed":
            failed += 1
        else:
            bad = False
            for sp in (rec.get("spans") or []):
                s, e = sp.get("start"), sp.get("end")
                if not (isinstance(s, int) and isinstance(e, int) and 0 <= s < e <= len(ans)):
                    bad = True
                    break
                if "text" in sp and ans[s:e] != sp["text"]:
                    bad = True
                    break
                pred.update(range(s, e))
            if bad:
                failed += 1
                pred = set()
            else:
                scored = True
                if rec.get("status") == "partial":
                    partial += 1
        if not gold:
            clean += 1
            if scored:
                clean_scored += 1
            if pred:
                clean_fa += 1
        tp += len(gold & pred)
        fn += len(gold - pred)
        fp += len(pred - gold)
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    return {"n_rows": len(rows), "char_tp": tp, "char_fp": fp, "char_fn": fn,
            "precision": round(p, 4), "recall": round(r, 4),
            "f1": round(2 * p * r / (p + r), 4) if (p + r) else 0.0,
            "unknown": unknown, "failed": failed, "partial": partial, "gold_unknown": gold_unknown,
            "clean_rows": clean, "clean_scored": clean_scored, "clean_false_alarm_rows": clean_fa,
            "clean_false_alarm_rate": round(clean_fa / clean_scored, 4) if clean_scored else None}


def stress_metrics(pairs, probe_preds):
    """Per-category accuracy where the pair's expected relation after the perturbation is `expected_probe`."""
    by = {}
    rows = []
    for p in pairs:
        cat = p.get("category", "na")
        st = by.setdefault(cat, {"n": 0, "correct": 0})
        st["n"] += 1
        pr = (probe_preds.get(p["id"]) or {})
        pred = pr.get("relation") if pr.get("status", "completed") == "completed" else None
        expected = p.get("expected") or p.get("expected_probe")
        ok = pred == expected
        if ok:
            st["correct"] += 1
        rows.append({"id": p["id"], "category": cat, "expected": expected,
                     "pred": pred, "ok": ok, "lang": p.get("lang")})
    tot_n = sum(v["n"] for v in by.values())
    tot_c = sum(v["correct"] for v in by.values())
    for cat, v in by.items():
        v["accuracy"] = round(v["correct"] / v["n"], 4) if v["n"] else None
    return {"n": tot_n, "correct": tot_c,
            "accuracy": round(tot_c / tot_n, 4) if tot_n else None,
            "per_category": by, "rows": rows}


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sanitize_report(samples, preds, span_samples=None, span_preds=None, extra=None):
    """Desensitized report: labels/offsets/metrics/ids only. No question, answer or evidence text."""
    rows = []
    for sid, row in samples.items():
        gold = (row.get("reference") or {}).get("relation")
        pr = preds.get(sid) or {}
        rows.append({"id": sid, "lang": row.get("lang"), "gold": gold,
                     "pred": pr.get("relation"), "status": pr.get("status", "missing"),
                     "span_count": len(pr.get("spans") or []),
                     "answer_len": len(row.get("answer") or "")})
    rep = {"schema": "yuejian-eval/sanitized-report/1",
           "relation_metrics": relation_metrics(samples, preds),
           "samples": rows}
    if span_samples is not None and span_preds is not None:
        rep["span_metrics"] = char_span_prf(span_samples, span_preds)
        rep["span_rows"] = [{"id": r["id"], "source": r.get("source"),
                             "gold_spans": r.get("gold_spans"),
                             "pred_spans": [[s["start"], s["end"]] for s in (span_preds.get(r["id"]) or {}).get("spans") or []],
                             "status": (span_preds.get(r["id"]) or {}).get("status", "unknown")}
                            for r in span_samples]
    if extra:
        rep.update(extra)
    rep["note"] = ("已脱敏：仅保留标识、标签、偏移与统计，不含问题/回答/证据原文；"
                   "不得据此指认个人或原始内容。")
    return rep


def build_payload(examples_dir=None):
    """Built-in dataset: real W02 span run + real W03 stress run + a small relation fixture.

    Resolves example data from a source checkout (`examples/`) or an installed wheel
    (`yuejian_tools/data/`); `examples_dir` / `$YUEJIAN_EXAMPLES` override."""
    from span_backend import find_examples_root
    ex = find_examples_root(examples_dir)
    if not ex:
        raise FileNotFoundError("找不到内置示例数据：请用 --examples 指定，或设置 YUEJIAN_EXAMPLES")
    span_samples = _load_jsonl(os.path.join(ex, "span_w02", "spans_w02_samples.jsonl"))
    span_preds = {}
    pred_path = os.path.join(ex, "span_w02", "w02_h0_preds.jsonl")
    if os.path.exists(pred_path):
        span_preds = {r["id"]: r for r in _load_jsonl(pred_path)}
    pairs = _load_jsonl(os.path.join(ex, "stress_w03", "stress_w03_pairs.jsonl"))
    probe = {}
    probe_path = os.path.join(ex, "stress_w03", "w03_probe_preds.jsonl")
    if os.path.exists(probe_path):
        probe = {r["id"]: {"status": "completed", **r} for r in _load_jsonl(probe_path)}
    relation_samples = {
        "r1": {"id": "r1", "question": "苹果属于什么？", "answer": "苹果是水果", "lang": "zh",
               "evidence": [{"id": "E1", "text": "苹果属于水果。"}],
               "reference": {"relation": "supports", "evidence_ids": ["E1"]}},
        "r2": {"id": "r2", "question": "会议几点？", "answer": "会议改到四点", "lang": "yue",
               "evidence": [{"id": "E1", "text": "会议由三点改到四点。"}],
               "reference": {"relation": "refutes", "evidence_ids": ["E1"]}},
        "r3": {"id": "r3", "question": "何时上线？", "answer": "计划明年上线", "lang": "zh",
               "evidence": [{"id": "E1", "text": "证据未提及计划。"}],
               "reference": {"relation": "insufficient", "evidence_ids": []}},
        "r4": {"id": "r4", "question": "今天气温？", "answer": "今天三十八度", "lang": "zh",
               "evidence": [{"id": "E1", "text": "今天气温高达三十八度。"}],
               "reference": {"relation": "supports", "evidence_ids": ["E1"]}},
    }
    preds_a = {
        "r1": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"], "spans": []},
        "r2": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"], "spans": []},
        "r3": {"status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []},
        "r4": {"status": "failed", "reason": "demo: backend unavailable", "spans": []},
    }
    preds_b = {
        "r1": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"], "spans": []},
        "r2": {"status": "completed", "relation": "refutes", "evidence_ids": ["E1"], "spans": []},
        "r3": {"status": "completed", "relation": "insufficient", "evidence_ids": [], "spans": []},
        "r4": {"status": "completed", "relation": "supports", "evidence_ids": ["E1"], "spans": []},
    }
    return {
        "provenance": {
            "span": "真实 H0（lettucedect-v2-mmbert-base）对 30 条工程样本的推理输出",
            "stress": "真实 g25 s17 对 42 条 W03 压力对的逐条预测",
            "relation": "演示夹具（4 条），仅用于核对界面，不代表模型性能",
        },
        "relation": {"samples": relation_samples, "predsA": preds_a, "predsB": preds_b},
        "span": {"samples": span_samples, "preds": span_preds},
        "stress": {"pairs": pairs, "probe": probe},
        "metrics": {
            "relationA": relation_metrics(relation_samples, preds_a),
            "relationB": relation_metrics(relation_samples, preds_b),
            "span": char_span_prf(span_samples, span_preds),
            "stress": stress_metrics(pairs, probe),
        },
    }


HTML = r"""<!doctype html>
<html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>YueJian Studio · 本地工作台</title>
<style>
:root{--ink:#142f42;--sea:#096761;--sea2:#00716d;--bg:#f3f6fa;--line:#dfebee;--warn:#b43430;--mark:#ffda98}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 system-ui,"Segoe UI","Microsoft YaHei",sans-serif}
header{background:linear-gradient(90deg,#08615c,#0a8f86);color:#fff;padding:14px 22px}
header b{font-size:17px;letter-spacing:.5px}
header small{display:block;color:#d7fbf7;font-weight:400}
nav{display:flex;gap:6px;padding:10px 18px;background:#fff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
nav button{border:1px solid var(--line);background:#fff;color:var(--ink);padding:7px 14px;border-radius:999px;cursor:pointer;font:inherit}
nav button.on{background:var(--sea);color:#fff;border-color:var(--sea)}
main{max-width:1120px;margin:auto;padding:18px 18px 60px}
.pane{display:none}.pane.on{display:block}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:12px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}
.kpi{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px}
.kpi b{display:block;font-size:22px;color:var(--sea2)}
.kpi small{color:#456378}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden}
th,td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{background:#eef6f5;color:#0b4f4a;font-weight:600}
tr.diff td{background:#fff7e6}
.chip{display:inline-block;padding:1px 9px;border-radius:999px;font-size:13px;border:1px solid}
.chip.supports{color:#0a6b2f;border-color:#b6e3c4;background:#eefaf1}
.chip.refutes{color:#a32722;border-color:#f0c3c0;background:#fdeeed}
.chip.insufficient{color:#7a5a06;border-color:#f0dda6;background:#fdf7e3}
.chip.missing{color:#5b6b78;border-color:#d6dee3;background:#f4f7f9}
mark{background:var(--mark);padding:0 1px;border-radius:3px}
.ans{font-size:16px;overflow-wrap:anywhere}
.ev{color:#3d5a6b;overflow-wrap:anywhere}
small.mut{color:#56707f}
.bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0}
input[type=file]{font:inherit}
button.act{background:var(--sea);color:#fff;border:none;border-radius:7px;padding:8px 13px;cursor:pointer;font:inherit}
button.ghost{background:#fff;color:var(--sea);border:1px solid var(--sea);border-radius:7px;padding:7px 12px;cursor:pointer;font:inherit}
.fail{color:var(--warn)}
@media print{nav,header .noprint,.bar,.noprint{display:none}body{background:#fff}}
</style>
<header><b>YUEJIAN / STUDIO</b><small>本地离线证据核验与可靠性工作台 · 所有数据留在本机，无网络请求</small></header>
<nav>
<button data-tab="overview" class="on">概览</button>
<button data-tab="samples">样本 · 证据高亮</button>
<button data-tab="stress">压力</button>
<button data-tab="compare">对照</button>
<button data-tab="export">脱敏导出</button>
</nav>
<main>
<section class="pane on" id="pane-overview">
  <div class="card bar noprint"><b>导入本地文件</b>
    <input type="file" id="files" multiple accept=".jsonl,.json">
    <span id="importmsg" class="mut">支持 JSONL：样本 / 预测 / 压力对</span>
    <button class="act" id="recompute">对导入数据重算指标</button>
  </div>
  <div class="card"><b>数据来源</b><div id="prov" class="mut"></div></div>
  <div class="grid" id="kpis"></div>
  <div class="card"><b>分类别（关系）</b><div style="overflow:auto"><table id="perclass"></table></div></div>
  <div class="card"><b>跨度定位（字符级）</b><div style="overflow:auto"><table id="spantab"></table></div></div>
</section>
<section class="pane" id="pane-samples">
  <div class="card bar"><b>样本</b><label class="mut"><input type="checkbox" id="onlywrong"> 只看错误</label>
  <small class="mut">回答中的黄色高亮 = 模型指出的问题片段</small></div>
  <div id="cards"></div>
</section>
<section class="pane" id="pane-stress">
  <div class="card"><b>压力对（扰动后期望关系）</b><div style="overflow:auto"><table id="stresscat"></table></div></div>
  <div class="card"><div style="overflow:auto"><table id="stressrows"></table></div></div>
</section>
<section class="pane" id="pane-compare">
  <div class="card bar"><b>A ↔ B 对照</b><label class="mut"><input type="checkbox" id="onlydiff"> 只看差异</label></div>
  <div class="card"><div style="overflow:auto"><table id="cmptab"></table></div></div>
</section>
<section class="pane" id="pane-export">
  <div class="card"><b>脱敏报告</b>
    <p class="mut">只含标识、标签、偏移与统计；不含问题 / 回答 / 证据原文。用于对外分享评测结论。</p>
    <div class="bar"><button class="act" id="dljson">下载 JSON</button>
      <button class="ghost" id="dlhtml">打印 / 存 PDF</button></div>
    <pre id="report" style="white-space:pre-wrap;background:#f7fafc;border:1px solid var(--line);border-radius:8px;padding:10px;max-height:420px;overflow:auto"></pre>
  </div>
</section>
</main>
<script>
const BUILTIN = __PAYLOAD__;
const MET = __METRICS__;
let S = JSON.parse(JSON.stringify(BUILTIN));
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const LABELS = ["supports","refutes","insufficient"];
const NAME = {supports:"支持",refutes:"反驳",insufficient:"证据不足",missing:"缺失",failed:"失败"};
const pct = v => v == null ? "—" : (100*v).toFixed(1) + "%";

document.querySelectorAll("nav button").forEach(b => b.onclick = () => {
  document.querySelectorAll("nav button").forEach(x => x.classList.toggle("on", x === b));
  document.querySelectorAll(".pane").forEach(p => p.classList.toggle("on", p.id === "pane-" + b.dataset.tab));
});

function relMetrics(samples, preds){
  const ALL = LABELS.concat(["missing"]);
  const per = {}, conf = {};
  ALL.forEach(g => { conf[g] = {}; ALL.forEach(p => { conf[g][p] = 0; }); });
  LABELS.forEach(l => { per[l] = {tp:0,fp:0,fn:0}; });
  const n = Object.keys(samples).length;
  const r4 = x => Math.round(x*1e4)/1e4;
  let correct = 0, completed = 0, unknown = 0, failed = 0, known = 0;
  for (const [sid, row] of Object.entries(samples)){
    const ref = row.reference || {};
    const gold = ("relation" in ref) ? ref.relation : "missing";   // match Python .get(...,"missing")
    const pr = preds[sid] || {};
    let pred;
    if (Object.keys(pr).length === 0) { pred = "missing"; unknown++; }        // Python `if not pr`
    else if (pr.status !== "completed") { pred = "missing"; failed++; }
    else { pred = ("relation" in pr) ? pr.relation : "missing"; completed++; }
    if ((gold in conf) && (pred in conf[gold])) conf[gold][pred] += 1;
    // KNOWN-ONLY scoring (mirror Python): unknown gold is not scoreable; excluded from
    // accuracy and macro-F1 (must NOT count a missing==missing as correct).
    if (!LABELS.includes(gold)) continue;
    known++;
    if (pred === gold) correct++;
    LABELS.forEach(l => { if (gold===l && pred===l) per[l].tp++; else if (gold===l) per[l].fn++; else if (pred===l) per[l].fp++; });
  }
  const f1s = LABELS.map(l => { const {tp,fp,fn} = per[l];
    const p = tp+fp ? tp/(tp+fp) : 0, r = tp+fn ? tp/(tp+fn) : 0;
    const f = (p+r) ? 2*p*r/(p+r) : 0;
    per[l].precision = r4(p); per[l].recall = r4(r); per[l].f1 = r4(f); return f; });
  return {n, completed, unknown, failed, known,
          accuracy: known ? r4(correct/known) : null,
          macro_f1: f1s.length ? r4(f1s.reduce((a,b)=>a+b,0)/f1s.length) : null,
          per_class: per, confusion: conf};
}
function spanMetrics(rows, preds){
  let tp=0, fp=0, fn=0, unknown=0, failed=0, partial=0, goldUnknown=0, clean=0, cleanScored=0, cleanFA=0;
  for (const r of rows){
    if (!("gold_spans" in r) || r.gold_spans === null) { goldUnknown++; continue; }
    const ans = r.answer || "";
    const cps = Array.from(ans);   // Unicode code points, NOT UTF-16 code units (spec: half-open code-point offsets)
    const gold = new Set(); (r.gold_spans||[]).forEach(([s,e]) => { for (let i=s;i<e;i++) gold.add(i); });
    const rec = preds[r.id];
    let pred = new Set(); let scored = false;
    if (!rec) unknown++;
    else if (rec.status === "failed") { failed++; }
    else {
      // "completed" OR "partial": partial means the answer was only partly scored (truncation) but
      // the produced spans are still real predictions -> they count, exactly like char_span_prf.
      let bad = false;
      for (const sp of (rec.spans||[])) {
        if (!(sp.start>=0 && sp.end<=cps.length && sp.start<sp.end)) { bad = true; break; }
        if (("text" in sp) && cps.slice(sp.start, sp.end).join("") !== sp.text) { bad = true; break; }
        for (let i=sp.start;i<sp.end;i++) pred.add(i);
      }
      if (bad) { failed++; pred = new Set(); }
      else { scored = true; if (rec.status === "partial") partial++; }
    }
    if (!gold.size) { clean++; if (scored) cleanScored++; if (pred.size) cleanFA++; }
    for (const i of gold) if (pred.has(i)) tp++; else fn++;
    for (const i of pred) if (!gold.has(i)) fp++;
  }
  const p = tp+fp ? tp/(tp+fp) : 0, r = tp+fn ? tp/(tp+fn) : 0;
  return {n_rows: rows.length, char_tp: tp, char_fp: fp, char_fn: fn, precision: p, recall: r,
          f1: (p+r) ? 2*p*r/(p+r) : 0, unknown, failed, gold_unknown: goldUnknown, partial, clean_rows: clean, clean_scored: cleanScored, clean_false_alarm_rows: cleanFA, clean_false_alarm_rate: cleanScored ? cleanFA/cleanScored : null};
}
function renderOverview(){
  const M = S.metrics;
  $('#prov').innerHTML = Object.entries(S.provenance||{}).map(([k,v]) => `<div><b>${esc(k)}</b> · ${esc(v)}</div>`).join("");
  const rm = M.relationA, sp = M.span, st = M.stress;
  const kpis = [
    ["关系准确率", pct(rm.accuracy), `n=${rm.n} 已完成 ${rm.completed} 缺失 ${rm.unknown} 失败 ${rm.failed}`],
    ["三态 macro F1", (rm.macro_f1==null?"—":rm.macro_f1.toFixed(3)), "支持 / 反驳 / 证据不足"],
    ["跨度字符 F1", (sp.f1==null?"—":(100*sp.f1).toFixed(1)+"%"), `P ${pct(sp.precision)} R ${pct(sp.recall)}`],
    ["跨度覆盖异常", `${sp.unknown} + ${sp.failed} + ${sp.partial||0}`, `缺测 + 失败 + 部分覆盖（共 ${sp.n_rows} 条；partial 照常计分）`],
    ["干净样本误报", `${sp.clean_false_alarm_rows}/${sp.clean_scored}`, "无错误样本被乱标的行数（分母=已评分干净行，失败/缺测不稀释）"],
    ["压力对准确率", pct(st.accuracy), `${st.correct}/${st.n} 条扰动期望`],
  ];
  $('#kpis').innerHTML = kpis.map(([k,v,s]) => `<div class="kpi"><small>${k}</small><b>${v}</b><small>${esc(s)}</small></div>`).join("");
  let h = "<tr><th>关系</th><th>精确率</th><th>召回率</th><th>F1</th></tr>";
  for (const l of LABELS){ const m = rm.per_class[l]||{};
    h += `<tr><td><span class="chip ${l}">${NAME[l]}</span></td><td>${pct(m.precision)}</td><td>${pct(m.recall)}</td><td>${pct(m.f1)}</td></tr>`; }
  $('#perclass').innerHTML = h;
  let sp2 = "<tr><th>指标</th><th>值</th></tr>";
  [["字符 TP / FP / FN", `${sp.char_tp} / ${sp.char_fp} / ${sp.char_fn}`],
   ["精确率", pct(sp.precision)], ["召回率", pct(sp.recall)], ["F1", pct(sp.f1)]]
    .forEach(([k,v]) => sp2 += `<tr><td>${k}</td><td>${v}</td></tr>`);
  $('#spantab').innerHTML = sp2;
}
function highlight(ans, spans){
  let out = "", last = 0;
  (spans||[]).slice().sort((a,b)=>a.start-b.start).forEach(sp => {
    if (sp.start < last) return;
    out += esc(ans.slice(last, sp.start)) + "<mark>" + esc(ans.slice(sp.start, sp.end)) + "</mark>";
    last = sp.end;
  });
  return out + esc(ans.slice(last));
}
function renderSamples(){
  const rows = S.span.samples || [], preds = S.span.preds || {};
  const onlyWrong = $('#onlywrong').checked;
  const html = rows.map(r => {
    const rec = preds[r.id] || {};
    const gold = (r.gold_spans||[]).length > 0;
    const predSpans = rec.spans || [];
    const bad = gold ? predSpans.length === 0 : predSpans.length > 0;
    if (onlyWrong && !bad) return "";
    const chip = (rec.status === "completed" || rec.status === "partial")
      ? `<span class="chip missing">${rec.status === "partial" ? "部分覆盖" : "已定位"} ${predSpans.length} 段</span>`
      : `<span class="chip missing fail">${esc(rec.status || "无预测")}</span>`;
    return `<details class="card" ${bad ? "open" : ""}><summary><b>${esc(r.id)}</b> · ${esc(r.source||"")} · ${esc(r.lang||"")}
      · 参考 ${gold ? "含错误" : "无错误"} · ${chip}</summary>
      <div class="ans">${highlight(r.answer, predSpans)}</div>
      <div class="ev">证据：${esc(((r.evidence||[])[0]||{}).text || "")}</div>
      ${rec.reason ? `<div class="fail">失败原因：${esc(rec.reason)}</div>` : ""}</details>`;
  }).join("");
  $('#cards').innerHTML = html || `<div class="card mut">没有匹配的样本</div>`;
}
function renderStress(){
  const M = S.metrics.stress;
  let h = "<tr><th>类别</th><th>n</th><th>答对</th><th>准确率</th></tr>";
  for (const [cat, v] of Object.entries(M.per_category))
    h += `<tr><td>${esc(cat)}</td><td>${v.n}</td><td>${v.correct}</td><td>${pct(v.accuracy)}</td></tr>`;
  $('#stresscat').innerHTML = h;
  let r = "<tr><th>id</th><th>类别</th><th>期望</th><th>模型</th><th>结果</th></tr>";
  for (const row of M.rows)
    r += `<tr class="${row.ok ? "" : "diff"}"><td>${esc(row.id)}</td><td>${esc(row.category)}</td>
      <td><span class="chip ${esc(row.expected)}">${NAME[row.expected]||esc(row.expected)}</span></td>
      <td>${row.pred ? `<span class="chip ${esc(row.pred)}">${NAME[row.pred]||esc(row.pred)}</span>` : "—"}</td>
      <td>${row.ok ? "✓" : "✗"}</td></tr>`;
  $('#stressrows').innerHTML = r;
}
function renderCompare(){
  const samples = S.relation.samples, A = S.relation.predsA, B = S.relation.predsB;
  const onlyDiff = $('#onlydiff').checked;
  let h = "<tr><th>id</th><th>参考</th><th>A</th><th>B</th><th>差异</th></tr>";
  for (const [sid, row] of Object.entries(samples)){
    const gold = (row.reference||{}).relation;
    const a = (A[sid]||{}).relation || (A[sid]||{}).status || "缺失";
    const b = (B[sid]||{}).relation || (B[sid]||{}).status || "缺失";
    const diff = a !== b;
    if (onlyDiff && !diff) continue;
    h += `<tr class="${diff ? "diff" : ""}"><td>${esc(sid)}</td>
      <td><span class="chip ${esc(gold)}">${NAME[gold]||esc(gold)}</span></td>
      <td>${esc(NAME[a]||a)}</td><td>${esc(NAME[b]||b)}</td><td>${diff ? "≠" : "="}</td></tr>`;
  }
  $('#cmptab').innerHTML = h;
}
function buildReport(){
  const rm = S.metrics.relationA, sp = S.metrics.span, st = S.metrics.stress;
  const rows = Object.entries(S.relation.samples).map(([sid, row]) => {
    const pr = (S.relation.predsA[sid]||{});
    return {id: sid, lang: row.lang, gold: (row.reference||{}).relation, pred: pr.relation, status: pr.status || "missing",
            span_count: (pr.spans||[]).length, answer_len: (row.answer||"").length};
  });
  return {schema: "yuejian-eval/sanitized-report/1",
    relation_metrics: rm, span_metrics: sp, stress_metrics: {n: st.n, correct: st.correct, accuracy: st.accuracy,
      per_category: st.per_category}, samples: rows,
    span_rows: (S.span.samples||[]).map(r => ({id: r.id, source: r.source, gold_spans: r.gold_spans,
      pred_spans: ((S.span.preds[r.id]||{}).spans||[]).map(s => [s.start, s.end]),
      status: (S.span.preds[r.id]||{}).status || "unknown"})),
    note: "已脱敏：仅保留标识、标签、偏移与统计，不含问题/回答/证据原文。"};
}
document.querySelectorAll("nav button,nav input").forEach(()=>{});
$('#onlywrong').onchange = renderSamples;
$('#onlydiff').onchange = renderCompare;
$('#files').onchange = ev => {
  const files = Array.from(ev.target.files || []);
  let counts = {sample:0, pred:0, stress:0, span_sample:0, span_pred:0, bad:0};
  Promise.all(files.map(f => f.text().then(t => [f.name, t]))).then(all => {
    for (const [name, text] of all){
      for (const line of text.split(/\r?\n/)){
        const s = line.trim(); if (!s) continue;
        let o; try { o = JSON.parse(s); } catch(e) { counts.bad++; continue; }
        if (o.gold_spans !== undefined) { S.span.samples.push(o); counts.span_sample++; }
        else if (o.spans !== undefined && o.id) { (S.span.preds)[o.id] = o; counts.span_pred++; }
        else if (o.expected !== undefined) { S.stress.pairs.push(o); counts.stress++; }
        else if (o.reference !== undefined) { S.relation.samples[o.id] = o; counts.sample++; }
        else if (o.relation !== undefined || o.status !== undefined) { S.relation.predsA[o.id] = o; counts.pred++; }
        else counts.bad++;
      }
    }
    $('#importmsg').innerHTML = `已读 ${files.length} 个文件：样本 ${counts.sample}、预测 ${counts.pred}、压力对 ${counts.stress}、跨度样本 ${counts.span_sample}、跨度预测 ${counts.span_pred}（无法识别 ${counts.bad}）`;
    renderSamples();
  });
};
$('#recompute').onclick = () => {
  S.metrics.relationA = relMetrics(S.relation.samples, S.relation.predsA);
  S.metrics.relationB = relMetrics(S.relation.samples, S.relation.predsB);
  S.metrics.span = spanMetrics(S.span.samples, S.span.preds);
  renderOverview(); renderSamples(); renderCompare();
};
$('#dljson').onclick = () => {
  const rep = buildReport();
  const blob = new Blob([JSON.stringify(rep, null, 2)], {type: "application/json"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "yuejian_sanitized_report.json"; a.click();
  $('#report').textContent = JSON.stringify(rep, null, 2);
};
$('#dlhtml').onclick = () => window.print();
$('#report').textContent = JSON.stringify(buildReport(), null, 2);
renderOverview(); renderSamples(); renderStress(); renderCompare();
</script>
</html>
"""


def build_html(payload, out_path):
    metrics = payload.get("metrics") or {}
    html_out = (HTML.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))
                    .replace("__METRICS__", json.dumps(metrics, ensure_ascii=False)))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html_out)
    return out_path


def main(argv=None):
    argv = argv or sys.argv
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "build":
        args = [a for a in argv[2:] if not a.startswith("--")]
        opts = [a for a in argv[2:] if a.startswith("--")]
        out = args[0] if args else os.path.join(ROOT, "dist", "studio_workbench.html")
        examples_dir = None
        for o in opts:
            if o.startswith("--examples="):
                examples_dir = o.split("=", 1)[1]
        payload = build_payload(examples_dir)
        payload["hashes"] = {}
        p = build_html(payload, out)
        print(json.dumps({"wrote": p, "bytes": os.path.getsize(p),
                          "span_f1": payload["metrics"]["span"]["f1"],
                          "stress_acc": payload["metrics"]["stress"]["accuracy"]}, ensure_ascii=False))
        return 0
    if cmd == "sanitize":
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument("--samples", required=True)
        ap.add_argument("--preds", required=True)
        ap.add_argument("--span-samples")
        ap.add_argument("--span-preds")
        ap.add_argument("--out", required=True)
        a = ap.parse_args(argv[2:])
        samples = {r["id"]: r for r in _load_jsonl(a.samples)}
        preds = {r["id"]: r for r in _load_jsonl(a.preds)}
        ss = _load_jsonl(a.span_samples) if a.span_samples else None
        sp = ({r["id"]: r for r in _load_jsonl(a.span_preds)} if a.span_preds else None)
        rep = sanitize_report(samples, preds, ss, sp,
                              extra={"inputs": {"samples_sha256": _sha(a.samples), "preds_sha256": _sha(a.preds)}})
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
        print(json.dumps({"wrote": a.out, "samples": len(rep["samples"]),
                          "accuracy": rep["relation_metrics"]["accuracy"]}, ensure_ascii=False))
        return 0
    print("unknown command", cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main())
