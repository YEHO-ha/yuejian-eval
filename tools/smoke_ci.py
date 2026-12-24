"""Torch-free CI smoke test: validate the eval pipeline end-to-end on the shipped v7 example.

Uses only the packaged predictions (examples/v7_pairwise/predictions_v7.jsonl + samples.jsonl),
so it runs in CI with no ML dependencies. Verifies the report/metrics path is wired correctly
and reproduces the documented v7 canto numbers within tolerance.

Run: python tools/smoke_ci.py
"""
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from yuejian_eval import calibration, load, selective_policy, summary  # noqa: E402
from local_backend import soft_band  # noqa: E402
from span_backend import find_examples_root  # noqa: E402

# Works from a source checkout (examples/ next to the repo) or from any directory when
# $YUEJIAN_EXAMPLES points at an examples root. The wheel does NOT ship the full example set
# (2.4 MB); only the small Studio demo subset lives in yuejian_tools/data/. Resolution happens
# at import time (pure string work), the FATAL check only inside main() so importing is safe.
_EX = find_examples_root()
if _EX:
    ROOT = pathlib.Path(_EX).resolve().parent if pathlib.Path(_EX).name == "examples" else pathlib.Path(_EX)

EX = ROOT / "examples" / "v7_pairwise"
EXPECT_MACRO = 0.8208
EXPECT_N = 123


def _require_examples():
    if os.path.isdir(str(EX)):
        return None
    print("smoke_ci needs the repository example set.\n"
          "  run it from the source checkout, e.g.  python tools/smoke_ci.py\n"
          "  or point at a checkout:               YUEJIAN_EXAMPLES=/path/to/repo/examples python -m yuejian_tools.smoke_ci\n"
          "The installed wheel only ships examples/span_w02 and examples/stress_w03 (Studio demo data).")
    return 2



def main():
    _rc = _require_examples()
    if _rc is not None:
        return _rc
    samples = load(EX / "samples.jsonl")
    predictions = load(EX / "predictions_v7.jsonl", samples)
    assert len(predictions) == EXPECT_N, f"expected {EXPECT_N} preds, got {len(predictions)}"
    print(f"PASS loaded samples+predictions (n={EXPECT_N})")

    result = summary(samples, predictions)
    macro = result.get("macro_f1")
    assert macro is not None, "summary missing macro_f1"
    assert abs(macro - EXPECT_MACRO) < 0.02, f"macro {macro} deviates from {EXPECT_MACRO}"
    print(f"PASS macro_f1={macro:.4f} ~ {EXPECT_MACRO} (tolerance 0.02)")

    cal = calibration(predictions, samples)
    assert cal and "ece" in cal and "accuracy" in cal, "calibration missing"
    assert 0.0 <= cal["ece"] <= 0.5, f"ece out of range: {cal['ece']}"
    print(f"PASS calibration acc={cal['accuracy']:.4f} ece={cal['ece']:.4f}")

    sel = selective_policy(predictions, samples)
    assert sel and "by_threshold" in sel, "selective_policy missing"
    print(f"PASS selective_policy thresholds={list(sel['by_threshold'].keys())[:3]}")

    assert "per_class" in result and "insufficient" in result["per_class"], "per_class missing"
    print("PASS per_class present")

    scored = [p for p in predictions.values() if p.get("scores") and len(p["scores"]) == 3]
    if scored:
        bands = {}
        for p in scored:
            b = soft_band(p["scores"])
            bands[b] = bands.get(b, 0) + 1
        assert sum(bands.values()) == len(scored), "band count mismatch"
        print(f"PASS soft_band distribution={bands}")

    # version-regression gate: shipped real g05-v4 D40K demo (rule vs first)
    from tools.version_regression import compare as vr_compare, load as vr_load
    EXR = ROOT / "examples" / "regionsel"
    reg = vr_compare(vr_load(EXR / "preds_first.jsonl"), vr_load(EXR / "preds_rule.jsonl"))
    assert reg["n"] == 4000, f"regionsel n={reg['n']} != 4000"
    assert reg["new_acc"] >= 0.95 and reg["transitions"]["regressed"] == 0, reg
    assert reg["coverage"]["ids_identical"] is True, reg["coverage"]
    print(f"PASS version_regression rule acc={reg['new_acc']:.4f} regressed={reg['transitions']['regressed']}")

    # version-regression slice gate: different id sets must be refused by default (exit 3), not silently compared
    import tempfile as _tf
    from tools import version_regression as _vr
    with _tf.TemporaryDirectory() as _td:
        pa = os.path.join(_td, "a.jsonl")
        pb = os.path.join(_td, "b.jsonl")
        with open(pa, "w", encoding="utf-8") as fh:
            fh.write('{"id":"a","predicted":"supports","gold":"supports"}\n{"id":"b","predicted":"refutes","gold":"refutes"}\n')
        with open(pb, "w", encoding="utf-8") as fh:
            fh.write('{"id":"a","predicted":"supports","gold":"supports"}\n{"id":"c","predicted":"refutes","gold":"refutes"}\n')
        rc_bad = _vr.main(["--base", pa, "--new", pb])
        rc_ok = _vr.main(["--base", pa, "--new", pb, "--allow-partial"])
    assert rc_bad == 3, f"id-mismatch rc={rc_bad} != 3"
    assert rc_ok == 0, f"--allow-partial rc={rc_ok} != 0"
    print("PASS version_regression id_slice_guard rc=3/allow_partial rc=0")

    # balanced-stress gate: real D40K 3-class 900 (must be balanced + macro reported)
    from tools.stress_report import load as sr_load, stress_report
    rep = stress_report(sr_load(ROOT / "examples" / "stress_balanced_real" / "preds_balanced.jsonl"))
    assert rep["imbalanced"] is False and rep["label_counts"]["insufficient"] == 300, rep["label_counts"]
    assert rep["macro_F1"] >= 0.90, f"balanced stress macro_F1={rep['macro_F1']}"
    print(f"PASS balanced_stress macro_F1={rep['macro_F1']:.4f} imbalanced={rep['imbalanced']}")

    # offline-report gate: render self-contained HTML (inline SVG, no network) and verify it
    from tools.report_html import render_report
    report_spec = {
        "title": "smoke report",
        "blocks": [
            {"type": "bars", "title": "balanced stress", "max": 1.0, "data": {"macro_F1": rep["macro_F1"]}},
            {"type": "table", "title": "version regression", "columns": ["metric", "value"],
             "rows": [["new_acc", reg["new_acc"]], ["regressed", reg["transitions"]["regressed"]]]},
        ],
    }
    html_text = render_report(report_spec)
    assert "<svg" in html_text and "<rect" in html_text, "offline report missing inline SVG"
    for bad in ("http://", "https://", "<script"):
        assert bad not in html_text.lower(), f"offline report not self-contained: {bad}"
    print("PASS offline_report inline_svg=True no_network=True")

    # per-language composition gate: route zh->q15, yue->g11 and verify unified metrics wiring
    from tools.compose import compose as cp_compose, load_lang, load_preds, metrics as cp_metrics, parse_lang_map
    EXC = ROOT / "examples" / "compose_demo"
    preds = {"zh": load_preds(EXC / "pred_zh.jsonl"), "yue": load_preds(EXC / "pred_yue.jsonl")}
    lang = load_lang(EXC / "samples.jsonl")
    gold = {}
    from tools.compose import _load_jsonl
    for r in _load_jsonl(EXC / "samples.jsonl"):
        ref = r.get("reference") or {}
        if "relation" in ref:
            gold[r["id"]] = ref["relation"]
    composed, missing = cp_compose(preds, lang, parse_lang_map("zh=zh,yue=yue"))
    cm = cp_metrics(composed, gold)
    assert cm["n"] == 488 and not missing, f"compose routed={cm['n']} missing={len(missing)}"
    assert cm["accuracy"] >= 0.90, f"compose accuracy={cm['accuracy']}"
    print(f"PASS compose routed={cm['n']} accuracy={cm['accuracy']:.4f} missing=0")

    # evidence-length quality routing gate: short/long model switch by length
    from tools.quality_route import route_by_length
    EXQ = ROOT / "examples" / "quality_route_demo"
    qsamples = list(_load_jsonl(EXQ / "samples.jsonl"))
    lens = {r["id"]: len(r.get("evidence", "")) for r in qsamples}
    qshort = load_preds(EXQ / "pred_short.jsonl")
    qlong = load_preds(EXQ / "pred_long.jsonl")
    routed, qmissing = route_by_length(lens, qshort, qlong, 100)
    assert len(routed) == len(qsamples) and not qmissing, f"quality_route routed={len(routed)} missing={len(qmissing)}"
    print(f"PASS quality_route routed={len(routed)} threshold=100")

    # binary prior adjustment gate: p(insufficient) down-weighting
    from tools.prior_adjust import run as pa_run, metrics as pa_metrics
    EXP = ROOT / "examples" / "prior_demo"
    prows = list(_load_jsonl(EXP / "probs.jsonl"))
    ppreds, pgold = pa_run(prows, 0.1)
    pm = pa_metrics(ppreds, pgold)
    assert pm["n"] == len(prows), f"prior_adjust n={pm['n']}"
    assert ppreds["b"] == "refutes", "prior_adjust failed to flip over-abstained sample b"
    print(f"PASS prior_adjust n={pm['n']} acc={pm['accuracy']:.4f}")

    # data-audit gate: duplicate/missing/length report on shipped samples
    from tools.audit_data import audit as au_audit, _load as au_load
    arep = au_audit(au_load(EX / "samples.jsonl"))
    assert arep["n"] == EXPECT_N, f"audit n={arep['n']}"
    assert arep["duplicate_id_count"] == 0, f"audit dup ids={arep['duplicate_ids']}"
    assert arep["text_len"]["mean"] > 0, "audit missing text length"
    print(f"PASS data_audit n={arep['n']} dup=0 imbalanced={arep['imbalanced']}")

    # annotation-kit gate: sample -> check(incomplete) -> fill -> check(complete) -> kappa identity
    from tools.annotate_kit import sample as ak_sample, check as ak_check, kappa as ak_kappa
    srows = list(_load_jsonl(EX / "samples.jsonl"))
    pilot = ak_sample(srows, n=10, seed=3)
    for r in pilot:
        r.setdefault("label", None)
    assert ak_check(pilot)["complete"] is False, "annotate_kit should flag unlabeled pilot"
    for i, r in enumerate(pilot):
        r["label"] = ("supports", "refutes", "insufficient")[i % 3]
    assert ak_check(pilot)["complete"] is True, "annotate_kit should accept complete labels"
    assert ak_kappa(pilot, pilot)["cohen_kappa"] == 1.0, "annotate_kit kappa identity != 1.0"
    print(f"PASS annotate_kit n={len(pilot)} kappa_identity=1.0")

    # human-loop gate: uncertainty-first curve on a shipped probs example
    from tools.human_loop import curve as hl_curve
    EXH = ROOT / "examples" / "human_loop_demo"
    hrep = hl_curve(list(_load_jsonl(EXH / "probs.jsonl")))
    assert hrep["n"] > 0 and hrep["model_acc"] is not None, "human_loop missing model_acc"
    assert hrep["curve"][-1]["hybrid_acc"] == 1.0, "human_loop 100% human should be perfect"
    assert hrep["curve"][0]["hybrid_acc"] == hrep["model_acc"], "human_loop 0% human should equal model acc"
    print(f"PASS human_loop n={hrep['n']} model_acc={hrep['model_acc']}")

    # audit-plan gate: sampling math must be self-consistent
    from tools.audit_plan import plan as ap_plan, upper_bound_zero_errors
    ap = ap_plan(989, 0.0819, 0.95, audited=36)
    assert ap["audit_n_for_detection"] == 36, "audit_plan detection size drift"
    assert 0.07 < ap["upper95_if_zero_errors"] < 0.09, "audit_plan upper bound off"
    assert 0.009 < upper_bound_zero_errors(300) < 0.011, "rule-of-three 300 should be ~1%"
    print(f"PASS audit_plan n_detect={ap['audit_n_for_detection']} ub300={upper_bound_zero_errors(300):.4f}")

    # service pipeline gate: end-to-end split + strategies on the shipped example
    from tools.service_pipeline import run as sp_run
    sp = sp_run(list(_load_jsonl(EXH / "probs.jsonl")))
    assert sp["auto"]["auto_n"] + sp["human_n"] == sp["n"], "pipeline split must cover all rows"
    assert "strategies" in sp and 0 <= sp["strategies"]["accept_as_is"] <= 1, "pipeline strategies bad"
    print(f"PASS service_pipeline n={sp['n']} auto={sp['auto']['auto_n']} accept={sp['strategies']['accept_as_is']}")

    # decode-consistency gate: binary decoding must never score below 3-class argmax on a binary task
    from labels import decode as dec
    EXD = ROOT / "examples" / "human_loop_demo"
    drows = [r for r in _load_jsonl(EXD / "probs.jsonl") if r.get("gold") in ("supports", "refutes")]
    assert drows, "decode gate needs binary-gold rows"
    a_arg = sum(1 for r in drows if dec(r["order"], r["probs"], "argmax") == r["gold"])
    a_bin = sum(1 for r in drows if dec(r["order"], r["probs"], "binary") == r["gold"])
    assert a_bin >= a_arg, f"binary decode ({a_bin}) below argmax ({a_arg}) on binary gold"
    assert dec(("supports", "refutes", "insufficient"), [0.2, 0.3, 0.5], "binary") == "refutes"
    print(f"PASS decode_consistency argmax={a_arg} binary={a_bin} n={len(drows)}")

    # archive-sweep gate: coverage must fall as confidence rises; recommend() must be self-consistent
    from tools.archive_sweep import sweep as as_sweep, recommend as as_rec
    asw = as_sweep(list(_load_jsonl(EXH / "probs.jsonl")), "argmax")
    covs = [r["coverage"] for r in asw["table"]]
    assert covs == sorted(covs, reverse=True), "archive sweep coverage not monotone"
    rec = as_rec(asw, 0.5)
    assert rec is None or rec["auto_acc"] >= 0.5, "archive sweep recommend inconsistent"
    print(f"PASS archive_sweep n={asw['n']} top_cov={covs[0]:.4f} recommended={rec is not None}")

    # pair-audit + scenario-config gates: paired training data must be legal; shipped V9 config must load
    from tools.pair_audit import audit as pair_audit
    good_pairs = [{"claim": "c", "evidence": "e1", "label": "supports", "neg_evidence": "e2", "neg_label": "insufficient"},
                  {"claim": "c2", "evidence": "e3", "label": "refutes", "neg_evidence": "e4", "neg_label": "insufficient"}]
    bad_pairs = good_pairs + [{"claim": "c3", "evidence": "same", "label": "supports", "neg_evidence": "same", "neg_label": "insufficient"}]
    assert pair_audit(good_pairs)["ok"] is True, "pair_audit rejected legal pairs"
    assert pair_audit(bad_pairs)["ok"] is False, "pair_audit missed identical negative"
    from tools.service_config import load as sc_load
    cfg = sc_load(ROOT / "examples" / "service_configs_v9.json")
    assert cfg["C_canto_legal"]["temp"] == 0.7 and cfg["A_tristate_zh"]["temp"] == 1.0, cfg
    print(f"PASS pair_audit legal=ok illegal=flagged; service_config scenarios={sorted(cfg)}")

    # stratified-reliability gate: buckets must partition rows and archived accuracy be reported per bucket
    from tools.stratified_eval import evaluate as se_eval
    s_probs = list(_load_jsonl(EXH / "probs.jsonl"))
    s_data = [{"id": r["id"], "evidence": r.get("evidence") or r.get("claim", "")} for r in s_probs]
    srep = se_eval(s_probs, s_data, by="len", mode="argmax")
    total = sum(v["n"] for v in srep["strata"].values())
    assert total == len([r for r in s_probs if r.get("order")]), f"strata n={total} != rows"
    print(f"PASS stratified_eval strata={len(srep['strata'])} total={total}")

    # multi-seed acceptance gate: per-seed metrics + mean/std + offline HTML with inline SVG
    from tools.acceptance import acceptance as ac_accept, render_spec_mixed as ac_spec
    HL = ROOT / "examples" / "human_loop_demo" / "probs.jsonl"
    accrep = ac_accept({"S": [str(HL), str(HL)]}, conf=0.9, margin=0.5)
    s = accrep["scenarios"]["S"]
    assert s["n_seeds"] == 2 and s["mean"]["coverage"] is not None, accrep
    assert s["std"]["coverage"] == 0.0, "identical seeds must have zero std"
    from tools.report_html import render_report as rr2
    html2 = rr2(ac_spec(accrep, "acc", notes="caveat"))
    assert "<svg" in html2 and "<table" in html2, "acceptance html missing blocks"
    print(f"PASS acceptance seeds={s['n_seeds']} cov={s['mean']['coverage']:.4f} html_ok=True")

    # conflict-audit gate: rule shortlist must flag the polarity-mismatch pair and leave clean rows alone
    from tools.audit_data import conflict_report as ad_conflict
    crows = [{"id": "c1", "claim": "他不是醫生", "evidence": "他是醫生", "label": "supports"},
             {"id": "c2", "claim": "他在1955年出生", "evidence": "他在1955年出生", "label": "supports"}]
    crep = ad_conflict(crows)
    assert crep["flagged"] == 1 and crep["items"][0]["id"] == "c1", crep
    assert "negation_polarity_opposite" in crep["by_reason"], crep["by_reason"]
    print(f"PASS conflict_audit flagged={crep['flagged']}/{crep['n']} reasons={sorted(crep['by_reason'])}")

    # conflict-queue gate: rule hit + low confidence goes into the human queue, high confidence does not
    from tools.service_pipeline import conflict_queue as sp_cq
    qrows = [{"id": "q1", "order": ["supports", "refutes", "insufficient"], "probs": [0.55, 0.3, 0.15], "gold": "refutes"},
             {"id": "q2", "order": ["supports", "refutes", "insufficient"], "probs": [0.95, 0.03, 0.02], "gold": "supports"}]
    qdata = [{"id": "q1", "claim": "他不是醫生也不是老師", "evidence": "他是醫生"},
             {"id": "q2", "claim": "他不是醫生也不是老師", "evidence": "他是醫生"}]
    cq = sp_cq(qrows, qdata, conf_min=0.9)["stats"]
    assert cq["queue_n"] == 1 and cq["queue_err_rate"] == 1.0, cq
    assert cq["err_recall_in_queue"] == 1.0, cq
    print(f"PASS conflict_queue n={cq['queue_n']} rate={cq['queue_rate']:.2f} err_recall={cq['err_recall_in_queue']:.2f}")

    # runnable V9 service config gate: every scenario (incl. E audit queue) resolves and runs from --config
    from tools import service_config as sc_mod
    from tools.service_pipeline import main as sp_main
    cfg_path = str(ROOT / "examples" / "service_configs_v9_demo.json")
    loaded = sc_mod.load(cfg_path)
    assert len(loaded) == 4, sorted(loaded)
    missing = [v["probs"] for v in loaded.values() if not os.path.exists(v["probs"])]
    assert not missing, f"demo config has missing probs: {missing}"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = sp_main(["--config", cfg_path])
    assert rc == 0, "service_pipeline --config failed"
    combo = json.loads(buf.getvalue())
    assert "E_audit_queue_zh" in combo["scenarios"], sorted(combo["scenarios"])
    q = combo["scenarios"]["E_audit_queue_zh"]["conflict_queue"]["stats"]
    assert "queue_rate" in q, q
    print(f"PASS service_config_demo scenarios={len(loaded)} queue_rate={q['queue_rate']:.3f}")

    # blind pilot gate: --gold-from expected + --blind must yield an answer-free sheet and a separate key
    from tools import annotate_kit as ak_mod
    td = tempfile.mkdtemp()
    dpath = os.path.join(td, "d.jsonl")
    with open(dpath, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"id": "z1", "claim": "c", "evidence": "e", "expected": "supports"}, ensure_ascii=False) + "\n")
    sheet = os.path.join(td, "pilot.jsonl"); keyf = os.path.join(td, "key.jsonl")
    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        rc = ak_mod.main(["sample", "--data", dpath, "--n", "1", "--out", sheet,
                          "--gold-from", "expected", "--blind", "--key-out", keyf])
    assert rc == 0, "annotate_kit blind sample failed"
    rec = json.loads(open(sheet, encoding="utf-8-sig").readline())
    assert "gold" not in rec and "expected" not in rec and rec["label"] is None, rec
    keyrec = json.loads(open(keyf, encoding="utf-8-sig").readline())
    assert keyrec["gold"] == "supports", keyrec
    print("PASS annotate_blind blind_sheet=True key_separated=True")

    # annotation-round status gate: empty sheets must report NEEDS_ANNOTATION with a blocker
    st = ak_mod.status({"A": [{"id": "1", "label": None}], "B": [{"id": "1", "label": None}]})
    assert st["verdict"] == "NEEDS_ANNOTATION" and st["blockers"], st
    st2 = ak_mod.status({"A": [{"id": "1", "label": "supports"}], "B": [{"id": "1", "label": "supports"}]})
    assert st2["verdict"] == "KAPPA_READY" and st2["pairwise_kappa"], st2
    print(f"PASS annotate_status empty={st['verdict']} filled={st2['verdict']}")

    # cross-condition probe gate: one-sided degradation must be reported as positive asymmetry
    from tools import xling_probe as xp_mod
    pa = [{"id": "1", "probs": [0.9, 0.05, 0.05], "gold": "supports"},
          {"id": "2", "probs": [0.1, 0.85, 0.05], "gold": "refutes"}]
    pb = [{"id": "1", "probs": [0.9, 0.05, 0.05], "gold": "supports"},
          {"id": "2", "probs": [0.8, 0.1, 0.1], "gold": "refutes"}]
    xrep = xp_mod.compare_conditions(pa, pb)
    assert xrep["delta_pp"] < 0 and xrep["asymmetry"] == 1, xrep
    print(f"PASS xling_probe delta={xrep['delta_pp']}pp asym={xrep['asymmetry']}")

    # W03 gate: shipped stress set must validate, and scoring must keep a fixed denominator
    from tools import stress_kit as sk_mod
    pairs_path = ROOT / "examples" / "stress_w03" / "stress_w03_pairs.jsonl"
    pairs = sk_mod.load_pairs(pairs_path)
    ok, vrep = sk_mod.validate(pairs)
    assert ok, vrep["problems"]
    probe = [{"id": p["id"], "relation": p["expected_probe"]} for p in pairs[:-1]]
    srep = sk_mod.score(pairs, probe)
    assert srep["n_pairs"] == len(pairs) and srep["unknown"] == 1, srep
    assert all(r["n"] >= 5 for r in srep["per_category"]), srep
    print(f"PASS stress_kit pairs={vrep['n_pairs']} cats={len(vrep['per_category'])} unknown={srep['unknown']}")

    # W02 gate: shipped real-span sample set is valid, and char-span scoring keeps a fixed denominator
    from span_backend import char_span_prf, validate_spans
    from tools import span_probe as sp_mod
    span_rows = sp_mod._load(ROOT / "examples" / "span_w02" / "spans_w02_samples.jsonl")
    srep2 = sp_mod.check(span_rows)
    assert srep2["ok"], srep2["problems"]
    assert len(span_rows) >= 30, len(span_rows)
    preds = {r["id"]: {"status": "completed",
                       "spans": [{"start": s, "end": e, "text": r["answer"][s:e]}
                                 for s, e in r["gold_spans"]]} for r in span_rows[:-1]}
    pout = char_span_prf(span_rows, preds)
    assert pout["n_rows"] == len(span_rows) and pout["unknown"] == 1, pout
    assert pout["precision"] == 1.0, pout
    print(f"PASS span_probe rows={srep2['n_rows']} sources={len(srep2['sources'])} unknown={pout['unknown']} f1={pout['f1']}")

    # W04 gate: Studio workbench builds one offline HTML (no remote refs), payload parses, metrics embedded
    import json as _json
    import re as _re
    import studio_workbench as swb
    _payload = swb.build_payload()
    _tmp = os.path.join(tempfile.mkdtemp(), "studio.html")
    swb.build_html(_payload, _tmp)
    with open(_tmp, encoding="utf-8-sig") as fh:
        _html = fh.read()
    for _bad in ("http://", "https://", "<script src", "<link "):
        assert _bad not in _html, _bad
    _m = _re.search(r"const BUILTIN = (\{.*?\});\nconst MET", _html, _re.S)
    assert _m, "payload not embedded"
    _data = _json.loads(_m.group(1))
    assert len(_data["span"]["samples"]) >= 30 and len(_data["stress"]["pairs"]) >= 40
    _met = _json.loads(_re.search(r"const MET = (\{.*?\});\nlet S", _html, _re.S).group(1))
    assert abs(_met["span"]["f1"] - _payload["metrics"]["span"]["f1"]) < 1e-9
    print(f"PASS studio_workbench bytes={len(_html)} span_rows={len(_data['span']['samples'])} "
          f"stress_pairs={len(_data['stress']['pairs'])}")

    # --- gate: relation metric known-only (P0) — unknown gold must NOT count as correct ---
    _ks = {"a": {"reference": {"relation": "supports"}}, "b": {"reference": {"relation": "refutes"}},
           "c": {"reference": {"relation": "insufficient"}}, "d": {"reference": {"relation": "supports"}},
           "e": {"reference": {"relation": "refutes"}},
           "f": {"reference": {}}, "g": {"reference": {"relation": None}},
           "h": {"reference": {}}, "i": {"reference": {}}}
    _kp = {"a": {"status": "completed", "relation": "supports"},
           "b": {"status": "completed", "relation": "supports"},
           "c": {"status": "completed", "relation": "insufficient"},
           "d": {"status": "failed", "relation": "supports"},
           "f": {"status": "completed", "relation": "supports"},
           "g": {"status": "completed", "relation": "refutes"},
           "i": {"status": "failed", "relation": "supports"}}
    _krm = swb.relation_metrics(_ks, _kp)
    assert _krm["known"] == 5, _krm
    assert abs(_krm["accuracy"] - 0.4) < 1e-9, _krm          # 2 correct / 5 known (NOT 4/9 = .4444)
    assert abs(_krm["macro_f1"] - 0.5) < 1e-9, _krm
    print(f"PASS relation-known-only known={_krm['known']} acc={_krm['accuracy']} macro={_krm['macro_f1']}")

    # --- gate: real-backend checker end-to-end plumbing (ML-free stub) ---
    import real_backend_check as rbc
    _rbc_out = os.path.join(tempfile.mkdtemp(), "rbc")
    _rbc_samples = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "demo", "examples.jsonl")
    _rbc = rbc.run(_rbc_samples, rbc.StubAdapter(), _rbc_out)
    assert _rbc["match"] and _rbc["per_class_match"], _rbc
    assert _rbc["n"] == 36 and _rbc["completed"] == 36, _rbc
    for _f in ("preds.jsonl", "report.json", "report.html"):
        assert os.path.exists(os.path.join(_rbc_out, _f)), _f
    print(f"PASS real_backend_check stub n={_rbc['n']} macro={_rbc['software_macro_f1']} match={_rbc['match']}")

    # --- gate: multi-model/seed paired compare + MDE (packaged canto360 g18 vs g34, real probs) ---
    import multiseed_compare as msc
    _ca = os.path.join(str(ROOT), "examples", "canto_legal", "canto_test360_probs.jsonl")
    _cb = os.path.join(str(ROOT), "examples", "canto_legal", "canto_test360_g34arm_probs.jsonl")
    _mc = msc.run({"g18": _ca, "g34": _cb})
    _pp = _mc["pairs"]["g18_vs_g34"]
    assert _mc["models"]["g18"]["n"] == 360 and _pp["n"] == 360, _pp
    assert abs(_pp["diff_pp"] + 17.78) < 0.1, _pp["diff_pp"]
    assert _pp["mcnemar"]["p"] < 0.05 and "detectable" in _pp["conclusion"], _pp
    print(f"PASS multiseed_compare g18={_mc['models']['g18']['acc']} g34={_mc['models']['g34']['acc']} "
          f"diff={_pp['diff_pp']}pp MDE={_pp['MDE_pp']}pp p={_pp['mcnemar']['p']}")

    # --- gate: backend registry end-to-end (openai-compatible via loopback mock; real HTTP, offline) ---
    import yuejian_eval as _yje
    import mock_server as _ms
    from backends import build_backend as _bb
    _srv, _thr, _url = _ms.start("insufficient_all")
    try:
        _ad = _bb({"kind": "openai", "base_url": _url, "model": "mock", "allow_http_loopback_mock": True})
        _s = _yje.load(os.path.join(str(ROOT), "examples", "v6_canto", "samples.jsonl"))
        _sub = {k: _s[k] for k in list(_s)[:5]}
        _pr = {o["id"]: {kk: vv for kk, vv in o.items() if kk != "id"} for o in _yje.infer(_sub, _ad)}
        assert len(_pr) == 5 and all(p["status"] == "completed" and p["relation"] == "insufficient"
                                     for p in _pr.values()), _pr
        assert len(_srv.requests) >= 5, len(_srv.requests)
        print(f"PASS backend_registry openai_loopback n=5 all=insufficient http_calls={len(_srv.requests)}")
    finally:
        _srv.shutdown()

    # --- gate: selective risk-coverage / AURC (packaged real canto360 probs) ---
    import lang_calib as _lc
    _rcrows = _lc._load(os.path.join(str(ROOT), "examples", "canto_legal", "canto_test360_probs.jsonl"))
    _rc = _lc.risk_coverage(_rcrows)
    assert 0.0 <= _rc["aurc"] <= 1.0, _rc
    assert _rc["curve"][-1]["coverage"] == 1.0 and abs(_rc["curve"][-1]["acc"] - _rc["base_acc"]) <= 1e-9, _rc["curve"][-1]
    print(f"PASS risk_coverage n={_rc['n']} base_acc={_rc['base_acc']} aurc={_rc['aurc']}")

    # --- gate: cross-validated temperature scaling (measured ECE / AURC before-after) ---
    _tcv = _lc.temperature_cv(_rcrows, folds=5)
    assert _tcv["folds"] == 5 and len(_tcv["temps"]) == 5, _tcv
    for _k in ("ece_before", "ece_after", "aurc_before", "aurc_after"):
        assert 0.0 <= _tcv[_k] <= 1.0, (_k, _tcv)
    print(f"PASS temperature_cv n={_tcv['n']} medianT={_tcv['median_T']} "
          f"ece {_tcv['ece_before']}->{_tcv['ece_after']} aurc {_tcv['aurc_before']}->{_tcv['aurc_after']}")

    # --- gate: calib_check ship/hold verdict (one-pass diagnostic) ---
    import calib_check as _cc
    _ccr = _cc.evaluate(_rcrows, min_acc=0.90, min_coverage=0.2)
    assert isinstance(_ccr["ship"], bool), _ccr
    assert ("SHIP" in _ccr["verdict"]) or ("DO NOT ship" in _ccr["verdict"]), _ccr["verdict"]
    assert 0.0 <= _ccr["aurc"] <= 1.0, _ccr
    print(f"PASS calib_check n={_ccr['n']} acc={_ccr['acc']} aurc={_ccr['aurc']} ship={_ccr['ship']}")

    # --- gate: threshold transferability (within pass-rate is a real number 0..1) ---
    import threshold_transfer as _tt
    _ttr = _tt.within(_rcrows, min_acc=0.90, min_coverage=0.2, splits=10, dev_frac=0.6)
    assert _ttr["splits"] == 10, _ttr
    assert _ttr["holdout_pass_rate"] is None or 0.0 <= _ttr["holdout_pass_rate"] <= 1.0, _ttr
    _ttx = _tt.cross({"canto360": _rcrows}, min_acc=0.90, min_coverage=0.2)
    assert "canto360" in _ttx["matrix"], _ttx
    print(f"PASS threshold_transfer within_pass={_ttr['holdout_pass_rate']} "
          f"fit_rate={_ttr['fit_rate']} median_tau={_ttr['median_tau']}")

    # --- gate: service_preflight config-driven gate (all_pass + exit semantics) ---
    import service_preflight as _spf
    _pf = _spf.run([("canto360", os.path.join(str(ROOT), "examples", "canto_legal", "canto_test360_probs.jsonl"),
                     0.9, 0.5)], min_acc=0.60, min_coverage=0.2)
    assert _pf["all_pass"], _pf
    print(f"PASS service_preflight n={_pf['scenarios']['canto360']['n']} all_pass=True")

    # --- gate: lang_report cross-language HTML (self-contained, two arms) ---
    import tempfile as _tf
    import lang_report as _lr
    _a = os.path.join(str(ROOT), "examples", "canto_legal", "canto_test360_probs.jsonl")
    _b = os.path.join(str(ROOT), "examples", "canto_legal", "canto_test360_g34arm_probs.jsonl")
    _rep = _lr.build("g18", _lc._load(_a), "g34", _lc._load(_b), min_acc=0.85, min_coverage=0.2)
    _html = _lr.render_html(_rep, "smoke")
    assert "g18" in _html and "g34" in _html and "http://" not in _html.lower() and "https://" not in _html.lower(), "html not self-contained"
    assert len(_rep["a"]["band_table"]) == 4 and "置信阈值带" in _html and "95%CI" in _html, "band table missing"
    _b90 = [x for x in _rep["b"]["band_table"] if abs(x["tau"] - 0.90) < 1e-9][0]
    assert _b90["auto_acc"] is not None and _b90["auto_acc_wilson"] is not None, _b90
    print(f"PASS lang_report delta={_rep['shift'].get('delta_pp')} agreement={_rep['shift'].get('agreement')} "
          f"band90 cov={_b90['coverage']} acc={_b90['auto_acc']} html_ok")

    # --- gate: repro_audit documented metrics reproduce from raw preds ---
    import repro_audit as _ra
    _spec = {"rule": {"min_acc": 0.85, "min_coverage": 0.2},
             "items": [{"name": "g18", "preds": _a,
                        "expect": {"acc": 0.6806, "ece10": 0.0634, "aurc": 0.2132, "ship": True}}]}
    _rr = _ra.run(_spec, base_dir=str(ROOT))
    assert _rr["all_match"], _rr["diffs"]
    print(f"PASS repro_audit all_match=True n_diffs={_rr['n_diffs']}")

    # --- gate: multi-source task stress (QA / summary / structured text) with a real model run ---
    import task_stress as ts_mod
    _pairs = ts_mod._load(str(ROOT / "examples" / "stress_tasks" / "task_pairs.jsonl"))
    _rep = ts_mod.check(_pairs)
    assert _rep["ok"], _rep["problems"]
    assert set(_rep["per_task"]) == {"qa", "summary", "table"}, _rep["per_task"]
    _preds = {r["id"]: r for r in ts_mod._load(str(ROOT / "examples" / "stress_tasks" / "task_preds_g25s17.jsonl"))}
    _out = ts_mod.score(_pairs, _preds)
    _recorded = _json.load(open(ROOT / "examples" / "stress_tasks" / "task_score_g25s17.json", encoding="utf-8-sig"))
    assert _out["accuracy"] == _recorded["accuracy"], (_out["accuracy"], _recorded["accuracy"])
    assert _out["n"] == len(_pairs) and _out["unknown"] == 0 and _out["failed"] == 0, (_out["n"], _out["unknown"], _out["failed"])
    assert all(v["accuracy"] > 0 for v in _out["per_task"].values()), _out["per_task"]
    print(f"PASS task_stress pairs={_out['n']} accuracy={_out['accuracy']} "
          f"per_task={ {k: v['accuracy'] for k, v in _out['per_task'].items()} }")

    # --- gate: REAL-text task stress (CFEVER train claims, 3 presentation shapes) ---
    _rpairs = ts_mod._load(str(ROOT / "examples" / "stress_tasks" / "task_pairs_real.jsonl"))
    _rrep = ts_mod.check(_rpairs, min_per_task=30, expected_tasks=("qa_short", "summary_para", "table_kv"))
    assert _rrep["ok"], _rrep["problems"]
    assert set(_rrep["per_task"]) == {"qa_short", "summary_para", "table_kv"}, _rrep["per_task"]
    _rpreds = {r["id"]: r for r in ts_mod._load(str(ROOT / "examples" / "stress_tasks" / "task_preds_real_g25s17.jsonl"))}
    _rout = ts_mod.score(_rpairs, _rpreds)
    _rrec = _json.load(open(ROOT / "examples" / "stress_tasks" / "task_real_score_g25s17.json", encoding="utf-8-sig"))
    assert _rout["accuracy"] == _rrec["accuracy"], (_rout["accuracy"], _rrec["accuracy"])
    assert _rout["n"] == 120 and _rout["unknown"] == 0 and _rout["failed"] == 0
    for _k, _v in _rrec["per_task"].items():
        assert _rout["per_task"][_k]["accuracy"] == _v["accuracy"], (_k, _rout["per_task"][_k], _v)
    print(f"PASS task_stress_real pairs={_rout['n']} accuracy={_rout['accuracy']} "
          f"per_shape={ {k: v['accuracy'] for k, v in _rout['per_task'].items()} }")

    # --- gate: HELD-OUT format stress (CFEVER dev pages, never seen in training) ---
    _dpairs = ts_mod._load(str(ROOT / "examples" / "stress_tasks" / "task_pairs_real_dev.jsonl"))
    _drep = ts_mod.check(_dpairs, min_per_task=30, expected_tasks=("qa_short", "summary_para", "table_kv"))
    assert _drep["ok"], _drep["problems"]
    assert {p["source"] for p in _dpairs} == {"CFEVER-dev"}, "held-out set must be dev-split only"
    _dpreds = {r["id"]: r for r in ts_mod._load(str(ROOT / "examples" / "stress_tasks" / "task_preds_real_dev_g25s17.jsonl"))}
    _dout = ts_mod.score(_dpairs, _dpreds)
    _drec = _json.load(open(ROOT / "examples" / "stress_tasks" / "task_real_dev_score_g25s17.json", encoding="utf-8-sig"))
    assert _dout["accuracy"] == _drec["accuracy"], (_dout["accuracy"], _drec["accuracy"])
    assert _dout["n"] == 120 and _dout["unknown"] == 0 and _dout["failed"] == 0
    print(f"PASS task_stress_heldout pairs={_dout['n']} accuracy={_dout['accuracy']} "
          f"per_shape={ {k: v['accuracy'] for k, v in _dout['per_task'].items()} }")

    # --- gate: 600-pair POWER set (dev+test pages) — n large enough to detect a 4pp effect ---
    _ppairs = ts_mod._load(str(ROOT / "examples" / "stress_tasks" / "task_pairs_600.jsonl"))
    _prep = ts_mod.check(_ppairs, min_per_task=150, expected_tasks=("qa_short", "summary_para", "table_kv"))
    assert _prep["ok"], _prep["problems"]
    assert {p["source"] for p in _ppairs} <= {"CFEVER-dev", "CFEVER-test"}, "power set must be held-out splits"
    assert len({p["page_title"] for p in _ppairs}) >= 300, "power set must not reuse a handful of pages"
    _ppreds = {r["id"]: r for r in ts_mod._load(str(ROOT / "examples" / "stress_tasks" / "task_preds_600_g25s17.jsonl"))}
    _pout = ts_mod.score(_ppairs, _ppreds)
    _prec = _json.load(open(ROOT / "examples" / "stress_tasks" / "task600_score_g25s17.json", encoding="utf-8-sig"))
    assert _pout["accuracy"] == _prec["accuracy"], (_pout["accuracy"], _prec["accuracy"])
    assert _pout["n"] == 600 and _pout["unknown"] == 0 and _pout["failed"] == 0
    print(f"PASS task_stress_power pairs={_pout['n']} accuracy={_pout['accuracy']} "
          f"se_pp={round((_pout['accuracy'] * (1 - _pout['accuracy']) / _pout['n']) ** 0.5 * 100, 2)}")

    # --- gate: stress-set CONSTRUCTOR (rules that were learned the hard way) ---
    import stress_build as _sb
    _corp = _sb.load_corpus(str(ROOT / "examples" / "stress_tasks" / "corpus_dev_mini.jsonl"))
    _built = _sb.build(_corp, per_shape=22, splits=("dev",), n_supports=9, n_refutes=8, n_insufficient=5, seed=31)
    _brep = _sb.check(_built)
    assert _brep["ok"], _brep["problems"]
    assert _brep["labels"].get("insufficient", 0) > 0, _brep["labels"]
    assert set(_brep["per_shape"]) == {"qa_short", "summary_para", "table_kv"}, _brep["per_shape"]
    print(f"PASS stress_build pairs={_brep['n']} labels={_brep['labels']}")

    # --- gate: calibration + selective prediction report on the 600-pair power set ---
    import calib_report as _cr
    _pairs = _cr._load(str(ROOT / "examples" / "stress_tasks" / "task_pairs_600.jsonl"))
    _preds = _cr._load(str(ROOT / "examples" / "stress_tasks" / "task_preds_600_g25s17.jsonl"))
    _rep = _cr.report(_pairs, _preds)
    assert _rep and _rep["overall"]["n"] == 600, _rep
    _o = _rep["overall"]
    assert abs(_o["accuracy"] - 0.805) < 1e-6, _o["accuracy"]
    assert 0.0 <= _o["ece"] < 0.15, _o["ece"]
    _sel = _o["selective_by_confidence"]
    assert _sel["0.5"] >= _sel["1.0"], _sel
    assert "ref<->ins deferral" in _cr.markdown(_rep)
    print(f"PASS calib_report n={_o['n']} acc={_o['accuracy']} ece={_o['ece']} sel50={_sel['0.5']}")

    # --- gate: fit a routing policy on one split, score it on another ---
    _rows = _cr._rows(_pairs, _preds)
    _fit = [r for r in _rows if r["source"] == "CFEVER-dev"]
    _ev = [r for r in _rows if r["source"] == "CFEVER-test"]
    _per = _cr.fit_policy(_fit, target=0.90, per_shape=True)["thresholds"]
    _glob = _cr.fit_policy(_fit, target=0.90, per_shape=False)["thresholds"]
    assert set(_per) == {"qa_short", "summary_para", "table_kv"}, _per
    _a = _cr.apply_policy(_ev, _per)
    _b = _cr.apply_policy(_ev, _glob)
    assert 0.0 < _a["coverage"] <= 1.0 and _a["auto_accuracy"] is not None, _a
    assert _b["auto_accuracy"] >= 0.85, _b
    print(f"PASS threshold_fit per_shape={{{', '.join('%s:%.2f' % (k, v) for k, v in _per.items())}}} "
          f"eval_cov={_a['coverage']} eval_acc={_a['auto_accuracy']} global_cov={_b['coverage']}")

    # --- gate: aggregation audit (concat vs map-reduce arms) ---
    import aggregate_audit as _aa
    _items = [{"uid": "a%d" % i, "claim": "c", "label": "supports",
               "evidence": [{"text": "x"}, {"text": "y"}]} for i in range(8)]
    _judge = lambda p, c: [0.9, 0.05, 0.05] if "\n" in p else [0.2, 0.1, 0.7]
    _arep = _aa.audit(_items, _judge)
    assert _arep["n"] == 8, _arep
    assert _arep["arms"]["concat"]["accuracy"] == 1.0, _arep["arms"]
    assert _arep["arms"]["vote"]["accuracy"] == 0.0, _arep["arms"]
    assert _arep["delta_concat_minus_vote_pp"] == 100.0, _arep["delta_concat_minus_vote_pp"]
    print(f"PASS aggregate_audit n={_arep['n']} concat={_arep['arms']['concat']['accuracy']} "
          f"vote={_arep['arms']['vote']['accuracy']} delta={_arep['delta_concat_minus_vote_pp']}pp")

    # --- gate: export task-stress prediction scores into the service pipeline and run it ---
    import service_pipeline as _sp
    import task_stress as _ts
    _prow, _drop = _ts.export_probs(_pairs, {r["id"]: r for r in _preds})
    assert len(_prow) == 600 and _drop == 0, (len(_prow), _drop)
    _prep = _sp.run(_prow, conf_min=0.80, margin_min=0.5)
    assert _prep["n"] == 600, _prep["n"]
    assert _prep["auto"]["coverage"] > 0.5, _prep["auto"]
    assert _prep["auto"]["auto_acc"] > _prep["model_acc"], _prep
    print(f"PASS service_e2e coverage={_prep['auto']['coverage']} auto_acc={_prep['auto']['auto_acc']} "
          f"model_acc={_prep['model_acc']} detect_rework={_prep['strategies']['detect_then_rework']}")

    # --- gate: fact-slot flags as a queue ordering key must report honestly ---
    _sr = _sp.slot_report(_prow, [{"id": p["id"], "claim": p["claim"], "evidence": p["evidence"]} for p in _pairs], conf_min=0.80)
    assert _sr["n"] == 600 and _sr["overall"]["err"] == 117, _sr["overall"]
    assert _sr["flags"]["overlap<0.5"]["err_rate"] > _sr["flags"]["overlap>=0.5"]["err_rate"], _sr["flags"]
    assert _sr["verdict"] in ("flag helps re-order the queue",
                              "no re-ordering gain: keep confidence as the only key"), _sr["verdict"]
    print(f"PASS slot_report n={_sr['n']} queue_err_rate={_sr['queue']['err_rate']} "
          f"overlap_lo={_sr['flags']['overlap<0.5']['err_rate']} vs hi={_sr['flags']['overlap>=0.5']['err_rate']} "
          f"verdict={_sr['verdict']!r}")

    # --- gate: binary projection must drop 3-class golds explicitly, not count them as errors ---
    _brows = _sp.binarize(_prow)
    _bdrop = sum(1 for r in _brows if r.get("_gold_dropped"))
    assert _bdrop == 150, _bdrop
    _brep = _sp.run(_brows, 0.80, 0.5)
    assert _brep["gold_dropped"] == 150 and _brep["n"] == 600, _brep
    assert abs(_brep["model_acc"] - 0.8556) < 1e-3, _brep["model_acc"]
    _trep = _sp.run(_prow, 0.80, 0.5)
    assert _brep["model_acc"] > _trep["model_acc"], (_brep["model_acc"], _trep["model_acc"])
    print(f"PASS binary_projection dropped={_bdrop} binary_acc={_brep['model_acc']} tristate_acc={_trep['model_acc']} "
          f"auto_acc@.80={_brep['auto']['auto_acc']}")

    # --- gate: controlled counterfactuals are paired, provable and audited ---
    import counterfactual_build as _cb
    _cf = _cb.build([{"id": "g1", "claim": "雞的總數量超過190億隻", "evidence": "雞的總數超過190億隻。", "label": "supports"},
                     {"id": "g2", "claim": "產量增長三成", "evidence": "產量增長三成。", "label": "supports"}],
                    kinds=["number"], per_kind=10)
    _cshape = {}
    for p in _cf:
        _cshape[p["shape"]] = _cshape.get(p["shape"], 0) + 1
    assert _cshape.get("number_control") == _cshape.get("number_alter") >= 1, _cshape
    _cpreds = {p["id"]: {"relation": ("refutes" if p["shape"].endswith("_alter") else "supports")} for p in _cf}
    _caud = _cb.audit(_cf, _cpreds)
    assert _caud["paired_gap"]["number"]["detection_gap_pp"] == 0.0, _caud["paired_gap"]
    print(f"PASS counterfactual pairs={_cshape} gap={_caud['paired_gap']['number']['detection_gap_pp']}pp")

    # --- gate: any HF relation model is usable, but only via a declared positional label order ---
    import backends as _bk
    _tri = _bk.build_backend({"kind": "local_tristate", "model_dir": "X",
                              "labels": ["supports", "refutes", "insufficient"]})
    _bi = _bk.build_backend({"kind": "local_tristate", "model_dir": "X", "labels": ["supports", "refutes"]})
    assert _tri.capabilities()["labels"] == ["supports", "refutes", "insufficient"], _tri.capabilities()
    assert _bi.capabilities()["labels"] == ["supports", "refutes"], _bi.capabilities()
    _bad = 0
    for cfg in ({"kind": "local_tristate", "model_dir": "X"},
                {"kind": "local_tristate", "labels": ["a", "b"]},
                {"kind": "local_tristate", "model_dir": "X", "labels": ["a", "a"]}):
        try:
            _bk.build_backend(cfg)
        except _bk.BackendError:
            _bad += 1
    assert _bad == 3, _bad
    print(f"PASS local_tristate labels={_tri.capabilities()['labels']} binary={_bi.capabilities()['labels']} "
          f"rejected_bad={_bad}")

    # --- gate: a post-hoc rule needs real flips on a holdout, not a one-row gain on the fit split ---
    import decision_rule as _dr
    _rows = _dr._load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "examples", "stress_tasks", "numeric_rule_rows_600.jsonl"))
    _fit = [r for r in _rows if "dev" in str(r.get("source"))]
    _hold = [r for r in _rows if "test" in str(r.get("source"))]
    _ft, _ht = _dr.sweep(_fit, [0.3]), _dr.sweep(_hold, [0.3])
    _aud = _dr.audit(_ft, _ht)
    assert _aud["promote"] is False, _aud
    print(f"PASS decision_rule fit_acc={_aud['fit_accuracy']} net={_aud['fit_net']} "
          f"holdout_acc={_aud['holdout_accuracy']} net={_aud['holdout_net']} promote=False")

    # --- gate: the packaged one-command demo still reproduces the documented numbers ---
    import demo as _demo
    _tmpd = tempfile.mkdtemp(prefix="yjdemo_")
    try:
        _sum = _demo.run_demo(_tmpd)
        assert _sum["n_samples"] == 36, _sum
        assert (_sum["fixed"], _sum["broke"]) == (1, 1), _sum
        assert os.path.exists(_sum["html"]), _sum
        print(f"PASS demo n={_sum['n_samples']} acc={_sum['accuracy_a']} fixed={_sum['fixed']} "
              f"broke={_sum['broke']} html=ok")
    finally:
        import shutil as _sh
        _sh.rmtree(_tmpd, ignore_errors=True)

    # --- gate: multi-rater agreement, gold assembly and the sampling plan behave ---
    import agreement as _ag
    _s = {"A": {"1": "supports", "2": "refutes", "3": "supports"},
          "B": {"1": "supports", "2": "insufficient", "3": "refutes"},
          "C": {"1": "supports", "2": "insufficient", "3": "insufficient"}}
    _fk = _ag.fleiss(_s)
    _gold, _unres = _ag.majority_gold(_s, min_agree=2)
    _pl = _ag.plan(0.7, 0.10, sims=40, grid=(30, 80, 200))
    assert _fk["fleiss_kappa"] is not None, _fk
    assert len(_gold) == 2 and len(_unres) == 1, (_gold, _unres)
    assert _pl["recommended_n"] is not None, _pl
    print(f"PASS agreement fleiss={_fk['fleiss_kappa']} gold={len(_gold)} unresolved={len(_unres)} "
          f"plan_n={_pl['recommended_n']}")

    # --- gate: blind pilot packet stays blind, key stays sealed, scoring path works ---
    import pilot_pack as _pp
    import tempfile as _tf
    _pair = [{"id": "s1", "claim": "c", "evidence": [{"text": "e"}], "expected": "supports", "shape": "qa_short", "source": "dev"},
             {"id": "s2", "claim": "c", "evidence": "e", "expected": "refutes", "shape": "table_kv", "source": "dev"}]
    _prob = [{"id": "s1", "order": ["supports", "refutes", "insufficient"], "probs": [0.4, 0.35, 0.25]},
             {"id": "s2", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]}]
    _items, _key, _nunc = _pp.select(_pair, _prob, n=2, seed=1)
    assert all("gold" not in it and it["label"] is None for it in _items), _items
    _td = _tf.mkdtemp(prefix="yjpilot_")
    try:
        _ip = os.path.join(_td, "items.jsonl")
        with open(_ip, "w", encoding="utf-8") as _fh:
            for _it in _items:
                _fh.write(json.dumps(_it, ensure_ascii=False) + "\n")
        _chk = _pp.check_items(_ip)
        assert _chk["clean"], _chk
        _rep = _pp.score({"A": {"s1": "supports", "s2": "refutes"},
                          "B": {"s1": "supports", "s2": "insufficient"}}, {"items": _key})
        assert _rep["gold"]["n"] == 1 and _rep["gold"]["unresolved"] == 1, _rep
        print(f"PASS pilot_pack blind={_chk['clean']} gold={_rep['gold']['n']} "
              f"unresolved={_rep['gold']['unresolved']} unc={_nunc}")
    finally:
        import shutil as _sh
        _sh.rmtree(_td, ignore_errors=True)

    # --- gate: difficulty grading must refuse to claim tiers it cannot support ---
    import difficulty as _df
    _dp = [{"id": "d1", "claim": "甲2023年營收100億", "evidence": [{"text": "甲2023年營收100億。"}],
            "expected": "supports", "shape": "qa_short", "source": "dev"},
           {"id": "d2", "claim": "乙裁員", "evidence": [{"text": "今日天氣晴朗。"}],
            "expected": "insufficient", "shape": "qa_short", "source": "dev"},
           {"id": "d3", "claim": "丙投資500億", "evidence": [{"text": "丙投資300億。"}],
            "expected": "refutes", "shape": "table_kv", "source": "dev"}]
    _dpr = [{"id": "d1", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
            {"id": "d2", "order": ["supports", "refutes", "insufficient"], "probs": [0.4, 0.35, 0.25]},
            {"id": "d3", "order": ["supports", "refutes", "insufficient"], "probs": [0.2, 0.7, 0.1]}]
    _dg = _df.grade(_dp, _dpr, tiers=3)
    _sc = _df.screen(_dp, _dpr, split="dev")
    assert "verdict" in _dg and _dg["n"] == 3, _dg
    assert _sc["n"] == 3 and "ranked" in _sc, _sc
    assert _df.signals(_dp[2])["numbers_missing_from_evidence"] == ["500"]
    print(f"PASS difficulty n={_dg['n']} verdict_ok={('verdict' in _dg)} signals={len(_sc['signals'])}")

    # --- gate: the review pack keeps measured numbers next to the must-not-claim list ---
    import review_pack as _rp
    _pack = _rp.build(probs_path=os.path.join("examples", "stress_tasks", "probs600.jsonl"))
    _html = _rp.to_html(_pack)
    assert _pack["sections"]["routing"]["n"] == 600, _pack["sections"]["routing"]
    assert len(_pack["unverified"]) >= 6 and len(_pack["falsified_mechanisms"]) >= 9, _pack
    assert "不得超出这两张表" in _html and "复现命令" in _html, "review pack lost its warning or reproduce section"
    print(f"PASS review_pack n={_pack['sections']['routing']['n']} "
          f"unverified={len(_pack['unverified'])} falsified={len(_pack['falsified_mechanisms'])} html=ok")

    # --- gate: cross-language slice must expose that a Chinese threshold does not carry over ---
    _yue = None
    for _cand in (os.path.join("examples", "canto_legal", "canto_test360_probs.jsonl"),
                  os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "canto_legal", "canto_test360_probs.jsonl")):
        if os.path.exists(_cand):
            _yue = _cand
            break
    if _yue:
        _xp = _rp.build(xling=["zh=" + os.path.join("examples", "stress_tasks", "probs600.jsonl"),
                               "yue=" + _yue])
        _xs = {x["name"]: x for x in _xp["sections"]["xling"]}
        assert _xs["zh"]["n"] == 600 and _xs["yue"]["n"] == 360, _xs
        assert _xs["zh"]["auto_acc"] > _xs["yue"]["auto_acc"], _xs
        assert "跨语言切片" in _rp.to_html(_xp)
        print(f"PASS xling zh_auto={_xs['zh']['auto_n']}@{_xs['zh']['auto_acc']} "
              f"yue_auto={_xs['yue']['auto_n']}@{_xs['yue']['auto_acc']}")

    # --- gate: per-language calibration must be allowed to answer "no usable band" ---
    import lang_calib as _lc
    _root = os.path.dirname(os.path.abspath(__file__))
    _dpath = _cpath = None
    for _base in ("examples/canto_legal", os.path.join(_root, "data", "canto_legal")):
        _d = os.path.join(_base, "canto_dev100_probs.jsonl")
        _c = os.path.join(_base, "canto_test360_probs.jsonl")
        if os.path.exists(_d) and os.path.exists(_c):
            _dpath, _cpath = _d, _c
            break
    if _dpath:
        _rep = _lc.run(_lc._load(_dpath), _lc._load(_cpath), min_acc=0.90, min_n=10)
        assert _rep["dev_n"] == 100 and _rep["test_n"] == 360, _rep
        assert _rep["chosen"] is None, _rep["chosen"]
        assert _rep["holds"] is False
        print(f"PASS lang_calib yue_dev_best={_rep['dev_best_available']['auto_acc']} "
              f"holdout@{_rep['holdout_at_dev_best']['tau']}={_rep['holdout_at_dev_best']['auto_n']}"
              f"@{_rep['holdout_at_dev_best']['auto_acc']} chosen=none")

    # --- gate: paired comparison must use the same items, not two unrelated accuracy numbers ---
    import paired_test as _pt
    _zh = _yq = None
    for _base in ("examples/canto_legal", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "canto_legal")):
        _a = os.path.join(_base, "canto_test360_zh_probs.jsonl")
        _b = os.path.join(_base, "canto_test360_probs.jsonl")
        if os.path.exists(_a) and os.path.exists(_b):
            _zh, _yq = _a, _b
            break
    if _zh:
        _pr = _pt.compare(_pt._load(_zh), _pt._load(_yq), boot=400, name_a="zh", name_b="yue")
        assert _pr["n"] == 360, _pr["n"]
        assert _pr["acc"]["zh"] > _pr["acc"]["yue"], _pr["acc"]
        assert _pr["mcnemar"]["p"] < 0.10, _pr["mcnemar"]
        print(f"PASS paired_test n={_pr['n']} zh={_pr['acc']['zh']} yue={_pr['acc']['yue']} "
              f"diff={_pr['diff']} mcnemar_p={_pr['mcnemar']['p']}")

    # --- gate: abstention must not be scored as a free lunch (equal-coverage comparison) ---
    import paired_test as _pt2
    _arm = None
    for _base in ("examples/canto_legal", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "canto_legal")):
        _cand = os.path.join(_base, "canto_test360_g34arm_probs.jsonl")
        _bsl = os.path.join(_base, "canto_test360_probs.jsonl")
        if os.path.exists(_cand) and os.path.exists(_bsl):
            _arm = (_bsl, _cand)
            break
    if _arm:
        _ec = _pt2.compare_equal_coverage(_pt2._load(_arm[0]), _pt2._load(_arm[1]), boot=400,
                                          name_a="baseline", name_b="arm")
        assert _ec["n_equal_coverage"] == 297, _ec["n_equal_coverage"]
        assert abs(_ec["full"]["diff"]) > 0.15, _ec["full"]["diff"]
        assert abs(_ec["equal_coverage"]["diff"]) < 0.08, _ec["equal_coverage"]["diff"]
        print(f"PASS equal_coverage n={_ec['n']} full_diff={_ec['full']['diff']:.4f} "
              f"equal_cov_diff={_ec['equal_coverage']['diff']:.4f}")

    # --- gate: the scenario sheet must show per-shape numbers and stay offline ---
    import scenario_sheet as _ss
    _pp = _mm = None
    for _base in ("examples/stress_tasks", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "stress_tasks")):
        _a = os.path.join(_base, "probs600.jsonl")
        _b = os.path.join(_base, "task_pairs_600.jsonl")
        if os.path.exists(_a) and os.path.exists(_b):
            _pp, _mm = _a, _b
            break
    if _pp:
        import tempfile as _tf
        _d = _tf.mkdtemp()
        _out = _ss.run(_pp, _mm, 0.90, 0.50, _d)
        assert _out["n"] == 600 and abs(_out["accuracy"] - 0.805) < 1e-3, _out
        assert set(_out["per_shape"]) == {"qa_short", "summary_para", "table_kv"}, _out["per_shape"]
        _h = open(_out["html"], encoding="utf-8-sig").read()
        assert "http" not in _h and "<script" not in _h, "scenario sheet must stay offline"
        print(f"PASS scenario_sheet n={_out['n']} acc={_out['accuracy']} cov={_out['coverage']} "
              f"auto={_out['auto_acc']} ece={_out['ece']}")

    # --- gate: one command must produce the whole offline bundle, with both denominators stated ---
    import bundle as _bd
    import tempfile as _tf2
    _pb = _mt = None
    for _base in ("examples/stress_tasks", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "stress_tasks")):
        _a = os.path.join(_base, "probs600.jsonl")
        _b = os.path.join(_base, "task_pairs_600.jsonl")
        if os.path.exists(_a) and os.path.exists(_b):
            _pb, _mt = _a, _b
            break
    if _pb:
        _dd = _tf2.mkdtemp()
        _bo = _bd.build_bundle(_pb, _dd, meta_path=_mt)
        for _f in ("index.html", "review_pack.html", "scenario_sheet.html", "pipeline.json"):
            assert os.path.exists(os.path.join(_dd, _f)), _f
        assert abs(_bo["coverage"] - 0.35) < 1e-3 and abs(_bo["sheet_coverage"] - 0.2733) < 1e-3, _bo
        _ix = open(os.path.join(_dd, "index.html"), encoding="utf-8-sig").read()
        assert "<script" not in _ix and "review_pack.html" in _ix and "scenario_sheet.html" in _ix
        print(f"PASS bundle n={_bo['n']} pipeline_cov={_bo['coverage']} sheet_cov={_bo['sheet_coverage']} "
              f"pages=4 offline=ok")

    # --- gate: shortcut audit must flag a cue that nearly answers the label (hack risk) ---
    import audit_data as _ad
    _sd = tempfile.mkdtemp()
    _sp = os.path.join(_sd, "sc.jsonl")
    with open(_sp, "w", encoding="utf-8") as _fh:
        for _i, (_c, _l) in enumerate([(1, "refutes"), (1, "refutes"), (0, "supports"), (0, "supports")]):
            _fh.write(json.dumps({"id": str(_i), "claim": "c", "evidence": "e" * 20,
                                  "label": _l, "cue": _c}) + "\n")
    _sr = _ad.shortcut_audit(_ad._load(_sp), "cue")
    assert _sr["shortcut_risk"] is True and _sr["precision"] == 1.0 and _sr["recall"] == 1.0, _sr
    _sm = _ad.shortcut_audit_multi(_ad._load(_sp), ["cue"])
    assert _sm["risk_fields"] == ["cue"] and _sm["cues"][0]["cue_field"] == "cue", _sm
    _ar = _ad.derive_cues([{"id": "1", "claim": "公司于2019年成立。", "evidence": "该公司于2020年成立。", "label": "refutes"},
                           {"id": "2", "claim": "公司于2019年成立。", "evidence": "该公司于2019年成立。", "label": "supports"}])
    _amt = _ad.shortcut_audit_multi(_ar, list(_ad.AUTO_CUES), positive="refutes")
    assert "num_mismatch" in _amt["risk_fields"], _amt
    print(f"PASS shortcut_audit risk={_sr['shortcut_risk']} prec={_sr['precision']} rec={_sr['recall']} multi_ok auto_ok")

    # --- gate: error decomposition must show a bucket's share of errors and its fixable ceiling ---
    import error_decomp as _ed
    _rows = _ed.attach([{"uid": "1", "gold": "refutes", "pred": "supports",
                         "claim": "A公司2019年成立", "evidence": "A公司2020年成立"}] * 2
                       + [{"uid": "2", "gold": "supports", "pred": "supports",
                           "claim": "A公司2019年成立", "evidence": "A公司2019年成立"}] * 8)
    _dr = _ed.summarize(_rows)
    assert _dr["n"] == 10 and _dr["total_errors"] == 2, _dr
    _hb = [b for b in _dr["buckets"] if b["bucket"] == "refutes|high"][0]
    assert _hb["errors"] == 2 and abs(_hb["share_of_errors_pct"] - 100.0) < 1e-9, _hb
    assert abs(_dr["top_bucket"]["ceiling_acc_if_fixed"] - 1.0) < 1e-9, _dr["top_bucket"]
    print(f"PASS error_decomp base={_dr['base_acc']} errors={_dr['total_errors']} "
          f"top={_dr['top_bucket']['bucket']} ceil={_dr['top_bucket']['ceiling_acc_if_fixed']}")

    # --- gate: arm x seed A/B must call a real difference real and a small one inconclusive ---
    import ab_seeds as _ab
    _n = 40
    _a = [{str(i): ("supports", "supports") for i in range(_n)} for _ in range(3)]
    _b = [{str(i): ("supports", "refutes" if i < 12 else "supports") for i in range(_n)} for _ in range(3)]
    _ab_rep = _ab.run([("A", _a), ("B", _b)])
    _pp = _ab_rep["pairs"]["A vs B"]
    assert _ab_rep["n"] == _n and _pp["mean_delta_pp"] == -30.0, _ab_rep
    assert _pp["pooled_b"] == 36 and _pp["pooled_c"] == 0, _pp
    assert _pp["verdict"] == "significant", _pp
    _m1 = [{str(i): ("supports", "supports") for i in range(_n)} for _ in range(3)]
    _m2 = [{str(i): ("supports", "refutes" if i < 1 else "supports") for i in range(_n)} for _ in range(3)]
    _ab_rep2 = _ab.run([("A", _m1), ("B", _m2)])
    assert _ab_rep2["pairs"]["A vs B"]["verdict"] in ("directional_only", "inconclusive"), _ab_rep2
    print(f"PASS ab_seeds n={_ab_rep['n']} delta={_pp['mean_delta_pp']} verdict={_pp['verdict']} "
          f"small_delta_verdict={_ab_rep2['pairs']['A vs B']['verdict']}")

    # --- gate: config matrix must flag cross-item-set differences as meaningless ---
    import config_matrix as _cm
    _cfg = "examples/service_configs_v9_matrix.json"
    if os.path.exists(_cfg):
        _m = _cm.build(_cfg)
        assert len(_m["rows"]) == 3, len(_m["rows"])
        assert len(_m["summary"]["warnings"]) == 2, _m["summary"]["warnings"]
        _r = {x["scenario"]: x for x in _m["rows"]}
        assert _r["C_canto_legal_g18"]["comparable_with"] == []
        print(f"PASS config_matrix rows=3 warnings=2 A_cov={_r['A_tristate_zh_g25']['coverage']} "
              f"B_cov={_r['B_binary_zh_proj']['coverage']}")

    # --- gate: sample-size arithmetic must be exact, not vibes (McNemar power) ---
    import power as _pw
    assert _pw.smallest_n(0.10, 0.03) == 915, _pw.smallest_n(0.10, 0.03)
    assert _pw.smallest_n(0.10, 0.05) == 295, _pw.smallest_n(0.10, 0.05)
    _m = _pw.mde(600, 0.10)
    assert 0.030 < _m < 0.050, _m
    assert _pw.power(600, 0.10, _m) >= 0.79, _pw.power(600, 0.10, _m)
    assert _pw.n_for_ci(0.03) == 1068 and _pw.n_for_ci(0.02) == 2401
    print(f"PASS power n600_mde={_m*100:.2f}pp n_for_3pp={_pw.smallest_n(0.10,0.03)} "
          f"n_for_ci3pp={_pw.n_for_ci(0.03)}")

    # --- gate: a Cantonese span artefact must ship per sub-task, and an unsure one must refuse to auto-archive ---
    import service_config as _sc
    import service_pipeline as _sp
    import span_dump as _sd
    assert _sd.row_prob([0.2, 0.9, 0.1]) == 0.9 and _sd.row_prob([]) == 0.0
    _cfg = os.path.join(_EX, "service_configs_span_yue.json")
    _scn = _sc.load(_cfg)
    assert sorted(_scn) == ["C_span_yue_misattr", "C_span_yue_version_check"], sorted(_scn)
    for _n, _s in _scn.items():
        assert _s["mode"] == "binary" and abs(_s["temp"] - 1.0) < 1e-9, (_n, _s["mode"], _s["temp"])
        assert _s["calib"]["policy"] == "refit_required", _n            # cross-language T is not verified
        assert _s["calib"]["domain"] == "yue", _n
    _vc = _sp.run(_sp._load(_scn["C_span_yue_version_check"]["probs"]), conf_min=0.8, margin_min=0.0)
    _mas = _scn["C_span_yue_misattr"]
    _mar = _sp.platt(_sp._load(_mas["probs"]), _mas["platt"][0], _mas["platt"][1])
    _ma = _sp.run(_mar, conf_min=_mas["conf"], margin_min=0.0)
    _raw = _sp.run(_sp._load(_mas["probs"]), conf_min=_mas["conf"], margin_min=0.0)
    assert _vc["model_acc"] >= 0.98 and _vc["auto"]["coverage"] >= 0.95 and _vc["auto"]["err_n"] == 0, _vc["auto"]
    assert _ma["model_acc"] < _vc["model_acc"], (_ma["model_acc"], _vc["model_acc"])
    assert _ma["auto"]["coverage"] <= 0.60 and _ma["auto"]["auto_acc"] >= 0.95, _ma["auto"]
    assert _ma["model_acc"] > _raw["model_acc"] + 0.15, (_ma["model_acc"], _raw["model_acc"])   # Platt must earn its place
    print(f"PASS span_yue_version_check acc={_vc['model_acc']} auto={_vc['auto']['coverage']} err={_vc['auto']['err_n']} "
          f"| misattr platt acc={_ma['model_acc']} (raw {_raw['model_acc']}) auto={_ma['auto']['coverage']} "
          f"auto_acc={_ma['auto']['auto_acc']}")


    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    import span_calib as _scal
    _val = _scal.load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "examples", "span_char", "chars_val_slice.jsonl"))
    _mis = _scal.load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "examples", "span_char", "chars_yue_mis_slice.jsonl"))
    _fit = _scal.fit_temperature(_val)
    assert 0.2 <= _fit["T"] <= 0.6, _fit["T"]
    assert _fit["nll_reduction"] > 0.4 and _fit["ece_T"] < _fit["ece_T1"], _fit
    _thr = _scal.choose_threshold(_val, _fit["T"], criterion="f1")
    assert _thr["plateau_flat"] and abs(_thr["thr"] - 0.5) <= 0.05, _thr
    _a = _scal.evaluate(_mis, _fit["T"], _thr["thr"])
    _b = _scal.evaluate(_mis, 1.0, _thr["thr"])
    assert abs(_a["f1"] - _b["f1"]) < 0.02 and _a["f1"] >= 0.85, (_a["f1"], _b["f1"])
    _hi = _scal.evaluate(_mis, _fit["T"], 0.9)
    _hi1 = _scal.evaluate(_mis, 1.0, 0.9)
    assert _hi["recall"] > _hi1["recall"] + 0.10, (_hi["recall"], _hi1["recall"])   # calibration buys usable high thresholds
    print(f"PASS span_calib T*={_fit['T']} nll {_fit['nll_T1']}->{_fit['nll_T']} ece {_fit['ece_T1']}->{_fit['ece_T']} "
          f"| thr={_thr['thr']} plateau={_thr['plateau_lo']}-{_thr['plateau_hi']} "
          f"| mis f1 {_a['f1']} (T=1 {_b['f1']}) | recall@0.9 T*{_hi['recall']} vs T1 {_hi1['recall']}")

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    import slot_num as _sn
    _np = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "examples", "num_slot", "yue_misattr_870.jsonl")
    _rows = _sn.load(_np)
    _au = _sn.audit(_rows, "surface")
    assert len(_rows) == 870 and _au["n_pos"] == 435, (len(_rows), _au["n_pos"])
    assert _au["f1"] >= 0.99 and _au["row_detect_pos"] >= 0.99, _au
    assert _au["row_false_alarm_neg"] == 0.0, _au
    _av = _sn.audit(_rows, "value")
    assert _av["f1"] >= 0.98 and _av["f1"] <= _au["f1"] + 1e-9, (_av["f1"], _au["f1"])
    assert _sn.mismatch_spans("喺1989年", "喺1992年") == [(1, 5)]
    assert _sn.mismatch_spans("喺1992年", "喺一九九二年", mode="value") == []
    print(f"PASS slot_num surface f1={_au['f1']} P={_au['precision']} R={_au['recall']} "
          f"row_detect={_au['row_detect_pos']} fa_neg={_au['row_false_alarm_neg']} | value f1={_av['f1']}")

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    import span_route as _sr
    _rp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "examples", "num_slot", "chars_yue_mis_870.jsonl")
    _rrows = _sr.load(_rp)
    _rr = _sr.audit(_rrows, gate=0.95, thr=0.5)
    assert _rr["char"]["f1"] >= 0.99 and _rr["row_false_alarm_neg"] == 0.0, _rr["char"]
    assert _rr["sources"]["rule"] == 435 and _rr["sources"]["model"] == 0, _rr["sources"]
    assert _rr["model_only_char"]["f1"] < 0.75, _rr["model_only_char"]
    _naive = _sr.audit(_rrows, gate=0.0)
    assert _naive["row_false_alarm_neg"] > 0.5 and _naive["char"]["f1"] < _rr["char"]["f1"], _naive["char"]
    assert _sr.route_row({"answer": "甲乙", "evidence": "甲乙", "scores": [0.6, 0.6]}, 0.95)[1] == "none"
    print(f"PASS span_route routed f1={_rr['char']['f1']} fa={_rr['row_false_alarm_neg']} sources={_rr['sources']} "
          f"| model-only f1={_rr['model_only_char']['f1']} | naive fallback f1={_naive['char']['f1']} "
          f"fa={_naive['row_false_alarm_neg']}")

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    import span_service as _svc
    _base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples")
    _cfg = _svc.load_config(os.path.join(_base, "service_configs_span_tasks.json"))
    _mis = _svc.load(os.path.join(_base, "num_slot", "chars_yue_mis_870.jsonl"))
    _ver = _svc.load(os.path.join(_base, "num_slot", "chars_yue_test_800.jsonl"))
    _all = _svc.audit_all(_cfg, {"num_misattr": _mis, "version_check": _ver})
    assert _all["n_tasks"] == 2 and _all["macro"]["f1"] >= 0.99, _all["macro"]
    assert _all["macro"]["row_false_alarm_neg"] <= 0.01, _all["macro"]
    assert _all["tasks"]["num_misattr"]["f1"] >= 0.99 and _all["tasks"]["num_misattr"]["row_false_alarm_neg"] == 0.0
    assert _all["tasks"]["version_check"]["f1"] >= 0.99 and _all["tasks"]["version_check"]["row_false_alarm_neg"] == 0.0
    _mo = _svc.audit_task(_mis, {"policy": "model_only", "scores": "x", "thr": 0.5})
    assert _mo["row_false_alarm_neg"] > 0.5, _mo["row_false_alarm_neg"]   # model alone is unsafe HERE
    _ro = _svc.audit_task(_ver, {"policy": "rule_only"})
    assert _ro["recall"] < 0.5 and _ro["row_false_alarm_neg"] == 0.0, _ro  # rule alone is blind THERE
    print(f"PASS span_service 2 tasks macro f1={_all['macro']['f1']} fa={_all['macro']['row_false_alarm_neg']} "
          f"| mis {_all['tasks']['num_misattr']['f1']}/{_all['tasks']['num_misattr']['sources']} "
          f"| ver {_all['tasks']['version_check']['f1']} | model-only-on-mis fa={_mo['row_false_alarm_neg']} "
          f"| rule-only-on-ver recall={_ro['recall']}")

    import record_select as _rsel
    _ver = _rsel.load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "examples", "num_slot", "chars_yue_test_800.jsonl"))
    _sel = _rsel.audit(_ver)
    assert _sel["coverage"] == 1.0 and _sel["agreement"] == 1.0, _sel
    assert len(_sel["per_rule"]) == 5 and all(v["agree"] == 1.0 for v in _sel["per_rule"].values()), _sel["per_rule"]
    assert _sel["mean_diff_f1_selected"] > 0.7 and _sel["mean_diff_f1_alternative"] < 0.05, _sel
    # end to end: raw rows (no evidence) -> preselect -> model reproduces the service number
    _raw = []
    for _r in _ver:
        _c = dict(_r); _c.pop("evidence", None); _raw.append(_c)
    _rep = _svc.audit_task(_raw, _cfg["tasks"]["version_check"])
    assert _rep["f1"] >= 0.99 and _rep["row_false_alarm_neg"] == 0.0 and _rep["sources"]["model"] == 532, _rep
    print(f"PASS record_select 5 templates coverage={_sel['coverage']} agreement={_sel['agreement']} "
          f"diffF1 sel={_sel['mean_diff_f1_selected']} alt={_sel['mean_diff_f1_alternative']} "
          f"| preselect e2e f1={_rep['f1']} fa={_rep['row_false_alarm_neg']}")

    _base2 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples", "num_slot")
    _para = _rsel.audit(_rsel.load(os.path.join(_base2, "record_select_paraphrase_800.jsonl")))
    _h1 = _rsel.audit(_rsel.load(os.path.join(_base2, "record_select_holdout_60.jsonl")))
    _h2 = _rsel.audit(_rsel.load(os.path.join(_base2, "record_select_holdout2_60.jsonl")))
    for _n, _p in (("paraphrase", _para), ("holdout", _h1), ("holdout2", _h2)):
        assert _p["coverage"] >= 0.99, (_n, _p["coverage"])
        assert _p["agreement"] == 1.0, (_n, _p["agreement"])      # never pick the wrong record
        assert _p["mean_diff_f1_selected"] > 0.7, (_n, _p["mean_diff_f1_selected"])
    print(f"PASS record_select paraphrases cov={_para['coverage']}/{_h1['coverage']}/{_h2['coverage']} "
          f"agreement=1.0 all | diffF1 {_para['mean_diff_f1_selected']}")

    _pool = _svc.load(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                   "examples", "num_slot", "pool_holdout_1k.jsonl"))
    _pm = _svc.audit_task(_pool, {"policy": "model_only", "thr": 0.5})
    _pr = _svc.audit_task(_pool, {"policy": "rule_only"})
    _pt = _svc.audit_task(_pool, {"policy": "rule_then_model", "gate": 0.95, "thr": 0.5})
    _psel = _rsel.audit(_pool)
    assert len(_pool) == 1000 and _pm["f1"] >= 0.99 and _pm["row_false_alarm_neg"] == 0.0, _pm
    assert _pr["precision"] == 1.0 and _pr["recall"] < 0.7, _pr
    assert _pt["f1"] < _pm["f1"], (_pt["f1"], _pm["f1"])     # rule-first hurts here -> config says model_only
    assert _psel["coverage"] == 1.0 and _psel["agreement"] == 1.0, _psel
    print(f"PASS pool_holdout 1000 unseen rows: model f1={_pm['f1']} fa={_pm['row_false_alarm_neg']} | rule "
          f"P={_pr['precision']} R={_pr['recall']} | rule_then_model {_pt['f1']} < model {_pm['f1']} | selector 1.0/1.0")

    _cv = _svc.route_curve(_pool, {"policy": "model_only", "thr": 0.5})
    assert len(_cv) == 6 and all(c["false_flag_share_of_clean"] == 0.0 for c in _cv), _cv
    assert [c["detect"] for c in _cv] == sorted([c["detect"] for c in _cv], reverse=True), _cv
    assert _cv[0]["auto_clean_miss"] < 0.01, _cv[0]
    _dec = _svc.decisions(_pool, {"policy": "model_only", "thr": 0.5}, "version_check")
    assert len(_dec) == 1000 and sum(1 for d in _dec if d["decision"] == "flagged") == 524, len(_dec)
    print(f"PASS span_service curve 6 points, detect {_cv[0]['detect']}->{_cv[-1]['detect']}, false flags 0 throughout, "
          f"auto-clean miss {_cv[0]['auto_clean_miss']}, decisions {len(_dec)}")

    import api_backend as _api
    _acfg = {"base_url": "http://127.0.0.1:9/v1/chat/completions", "model": "m", "temperature": 0.0, "max_tokens": 8,
             "labels": ["supports", "refutes", "insufficient"]}
    _areq = _api.build_request({"id": "x", "question": "claim", "evidence": ["e1", "e2"]}, _acfg)
    assert _areq["payload"]["messages"][0]["content"].count("e1") == 1, _areq["payload"]
    assert "Authorization" not in _areq["headers"], "no key must be invented when api_key_env is unset"
    _adry = _api.predict([{"id": "x", "question": "claim", "evidence": "ev"}], _acfg, dry_run=True)
    assert _adry[0]["ok"] and _adry[0]["dry_run"], _adry
    assert _api.parse_label("insufficient", _acfg) == "insufficient"
    assert _api.parse_label("maybe", _acfg) is None
    _asum = _api.summarize([{"ok": True, "label": "refutes"}, {"ok": False, "error": "http_500"}])
    assert (_asum["ok"], _asum["error"], _asum["error_rate"]) == (1, 1, 0.5), _asum
    print("PASS api_backend dry-run/prompt/label/summary (mock server covered by test_api_backend)")

    import gate_fit as _gf
    _hrows = list(_load_jsonl(EXH / "probs.jsonl"))
    _gf_fit = _gf.fit(_hrows, target_acc=0.95, min_coverage=0.1)
    assert _gf_fit["ok"] and 0.0 < _gf_fit["coverage"] <= 1.0, _gf_fit
    _gf_chk = _gf.score(_hrows, _gf_fit["gate"]["conf"], _gf_fit["gate"]["margin"])
    assert _gf_chk["auto_n"] == _gf_fit["auto_n"], (_gf_chk, _gf_fit)
    # the fitted gate must actually satisfy the declared rule on the data it was fitted on
    assert _gf_chk["auto_acc"] >= 0.95 - 1e-9, _gf_chk
    # a stricter gate can never archive more rows than a looser one
    assert _gf.score(_hrows, 0.99, 0.9)["auto_n"] <= _gf_chk["auto_n"]
    _gf_cmp = _gf.compare(_hrows, _hrows, target_acc=0.95, min_coverage=0.1, names=("a", "b"))
    assert _gf_cmp["verdict"] == "gate transfers cleanly", _gf_cmp
    print(f"PASS gate_fit gate={_gf_fit['gate']} coverage={_gf_fit['coverage']:.3f} "
          f"acc={_gf_fit['auto_acc']:.3f} n={_gf_fit['n']}")

    import contamination_audit as _ca
    _ca_rows = list(_load_jsonl(ROOT / "examples" / "v6_canto" / "samples.jsonl"))
    _ca_same = _ca.audit(_ca_rows, [("same", _ca_rows)])
    _rep = _ca_same["sets"]["same"]
    assert _rep["n"] == len(_ca_rows) and _rep["flags"].get("exact_claim") == len(_ca_rows), _rep["flags"]
    assert _rep["verdict"].startswith("contaminated"), _rep["verdict"]
    _ca_clean = _ca.audit(_ca_rows, [("other", [{"id": "z", "question": "\u4eca\u5929\u5929\u6c23\u6674\u6717\u9069\u5408\u51fa\u6d77\u3002",
                                                 "evidence": [{"id": "e0", "text": "\u6d77\u9762\u98a8\u529b\u4e09\u7d1a\u3002"}]}])])
    assert _ca_clean["sets"]["other"]["flagged_rows"] == 0, _ca_clean["sets"]["other"]
    assert _ca_clean["exact_claim_hits_total"] == 0
    print(f"PASS contamination_audit self-overlap={_rep['flagged_rate']:.2f} tiers={sorted(_rep['flags'])}")

    import abstain_audit as _aa
    _aa_rows = list(_load_jsonl(EXH / "probs.jsonl"))
    _aa = _aa.audit(_aa_rows, _aa_rows)
    assert _aa["three_class"]["n"] > 0 and _aa["two_way"]["n"] > 0, (_aa["three_class"]["n"], _aa["two_way"]["n"])
    assert _aa["paired"]["two_way"]["p"] >= 0.99 and _aa["two_way"]["delta_vs_baseline"] == 0.0, _aa["paired"]
    print(f"PASS abstain_audit 3c={_aa['three_class']['macro_f1']:.3f} "
          f"2way n={_aa['two_way']['n']} acc={_aa['two_way']['acc']:.3f}")

    import error_anatomy as _ea
    _ea_rows = list(_load_jsonl(EXH / "probs.jsonl"))
    _ea_rep = _ea.anatomy(_ea_rows)
    _ea_gold = [r for r in _ea_rows if _ea.pred_of(r) is not None]
    assert _ea_rep["n"] == len(_ea_gold) and _ea_rep["errors_total"] >= 1, _ea_rep["n"]
    assert _ea_rep["verdict"] in ("representation", "threshold_may_help", "no_errors"), _ea_rep["verdict"]
    # the same rows compared with themselves must show zero confident-vs-close ambiguity in the verdict
    for _g, _v in _ea_rep["classes"].items():
        assert _v["verdict"] in ("representation", "threshold_may_help", "no_errors", "no_rows"), _v
    print(f"PASS error_anatomy rows={_ea_rep['n']} errors={_ea_rep['errors_total']} "
          f"confident_share={_ea_rep['confident_share']} verdict={_ea_rep['verdict']}")

    print("ALL SMOKE CHECKS PASSED - eval pipeline OK (no ML deps required)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
