"""Independent-install verification: build the wheel, install it into a clean --target
(no deps), and run the workbench *from the installed copy only* (source tree off sys.path).

This proves the "install and run" claim end-to-end for the shipped artifact:
  - the wheel builds from the current tree
  - import yuejian_eval resolves inside the install target (not the repo)
  - `python -m yuejian_tools.demo` runs offline and writes a self-contained Studio report
  - `python -m yuejian_tools.check_examples` runs the packaged fixture (rc 0)
  - the real CLI scores EXTERNAL files (copied fixtures) -> JSON report with total=36
  - the real CLI runs a registry backend via `--backend-config` (offline mock) -> total=36, coverage=1.0

Run:  python verify_install.py            (exit 0 only if every step passes)
Prints one JSON summary on the last line. No network; offline.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
DATA = os.path.join(REPO, "data")


def _run(args, cwd, env, timeout=300):
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    return p


def _env(site):
    e = dict(os.environ)
    e["PYTHONPATH"] = site
    e["PYTHONIOENCODING"] = "utf-8"
    e.pop("PYTHONHOME", None)
    return e


def _self_contained(html):
    low = html.lower()
    bad = [b for b in ("http://", "https://", "<iframe", "<script src") if b in low]
    return (not bad), bad


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify an installed wheel end-to-end.")
    parser.add_argument("--wheel", help="Use this existing wheel instead of rebuilding from the working tree.")
    parser.add_argument("--require-sha256", help="Fail unless the selected wheel has this exact SHA256.")
    args = parser.parse_args(argv)
    work = tempfile.mkdtemp(prefix="yj_install_")
    dist = os.path.join(work, "dist")
    site = os.path.join(work, "site")
    out = os.path.join(work, "out")
    for d in (dist, site, out):
        os.makedirs(d, exist_ok=True)
    result = {"steps": {}, "ok": False}

    # 1) use the exact delivered wheel when requested; otherwise build a fresh one.
    if args.wheel:
        wheel = os.path.abspath(args.wheel)
        if not os.path.isfile(wheel):
            result["error"] = "wheel_not_found"; result["wheel"] = wheel
            print(json.dumps(result, ensure_ascii=False)); return 1
        import hashlib
        h = hashlib.sha256(open(wheel, "rb").read()).hexdigest()
        if args.require_sha256 and h.lower() != args.require_sha256.lower():
            result["error"] = "wheel_sha256_mismatch"; result["expected_sha256"] = args.require_sha256
            result["actual_sha256"] = h
            print(json.dumps(result, ensure_ascii=False)); return 1
        result["steps"]["build"] = {"rc": 0, "wheel": [os.path.basename(wheel)],
                                    "sha256": h, "bytes": os.path.getsize(wheel),
                                    "source": "existing_wheel"}
    else:
        b = _run([PY, "-m", "pip", "wheel", ".", "--no-deps", "--no-build-isolation", "-w", dist], REPO, dict(os.environ))
        wheels = [f for f in os.listdir(dist) if f.endswith(".whl")] if os.path.isdir(dist) else []
        result["steps"]["build"] = {"rc": b.returncode, "wheel": wheels[:1]}
        if b.returncode != 0 or not wheels:
            result["error"] = "build_failed"; result["stderr"] = b.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1
        wheel = os.path.join(dist, wheels[0])
        import hashlib
        _h = hashlib.sha256()
        with open(wheel, "rb") as _fh:
            for _b in iter(lambda: _fh.read(1 << 20), b""):
                _h.update(_b)
        result["steps"]["build"]["sha256"] = _h.hexdigest()
        result["steps"]["build"]["bytes"] = os.path.getsize(wheel)

    # 2) install --target (no deps)
    i = _run([PY, "-m", "pip", "install", "--no-deps", "--target", site, wheel], work, dict(os.environ))
    result["steps"]["install"] = {"rc": i.returncode}
    if i.returncode != 0:
        result["error"] = "install_failed"; result["stderr"] = i.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    env = _env(site)

    # 3) import must resolve inside the install target
    imp = _run([PY, "-c", "import yuejian_eval,sys;print(yuejian_eval.__file__)"], work, env)
    f = (imp.stdout or "").strip()
    resolves_to_site = bool(f) and os.path.abspath(f).startswith(os.path.abspath(site))
    result["steps"]["import_from_site"] = {"rc": imp.returncode, "file": f, "ok": resolves_to_site}
    if not resolves_to_site:
        result["error"] = "import_not_from_site"; print(json.dumps(result, ensure_ascii=False)); return 1

    # 4) module demo from the installed copy
    dmet = _run([PY, "-m", "yuejian_tools.demo", "--out", out], work, env)
    htmls = [x for x in os.listdir(out) if x.endswith(".html")] if os.path.isdir(out) else []
    demo_ok = dmet.returncode == 0 and bool(htmls)
    sc_ok, sc_bad = (True, [])
    if htmls:
        with open(os.path.join(out, htmls[0]), encoding="utf-8") as fh:
            html = fh.read()
        sc_ok, sc_bad = _self_contained(html)
        demo_ok = demo_ok and ("YueJian Studio" in html)
    result["steps"]["demo"] = {"rc": dmet.returncode, "html": htmls[:1], "self_contained": sc_ok, "bad_refs": sc_bad, "ok": demo_ok}
    if not demo_ok:
        result["error"] = "demo_failed"; result["stderr"] = dmet.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 4b) Studio e2e from the installed copy: task-stress check + redact selftest + compare report
    sdata = os.path.join(site, "yuejian_tools", "data")
    tp = os.path.join(sdata, "stress_tasks", "task_pairs.jsonl")
    ts = _run([PY, "-m", "yuejian_tools.task_stress", "check", tp], work, env)
    rs = _run([PY, "-m", "yuejian_tools.redact", "--selftest"], work, env)
    cmpd = os.path.join(work, "cmp"); os.makedirs(cmpd, exist_ok=True)
    _gen = (
        "import io,json,sys\n"
        "D=sys.argv[1];O=sys.argv[2]\n"
        "order=['supports','refutes','insufficient']\n"
        "ex={json.loads(l)['id']:json.loads(l) for l in io.open(D+'/examples.jsonl',encoding='utf-8-sig') if l.strip()}\n"
        "def dump(pf,op):\n"
        " rows=[]\n"
        " for l in io.open(pf,encoding='utf-8-sig'):\n"
        "  if not l.strip():continue\n"
        "  p=json.loads(l);e=ex.get(p['id'])\n"
        "  if not e:continue\n"
        "  rows.append({'id':p['id'],'order':order,'probs':[1.0 if x==p.get('relation') else 0.0 for x in order],'gold':e['reference']['relation']})\n"
        " io.open(op,'w',encoding='utf-8',newline='\\n').write('\\n'.join(json.dumps(r) for r in rows)+'\\n')\n"
        "dump(D+'/demo-a.jsonl',O+'/pa.jsonl');dump(D+'/demo-b.jsonl',O+'/pb.jsonl')\n"
    )
    mb = _run([PY, "-c", _gen, os.path.join(sdata, "demo"), cmpd], work, env)
    cmp_html = os.path.join(cmpd, "compare.html")
    mc = _run([PY, "-m", "yuejian_tools.model_compare_report", "--a", os.path.join(cmpd, "pa.jsonl"),
               "--b", os.path.join(cmpd, "pb.jsonl"), "--data", os.path.join(sdata, "demo", "examples.jsonl"),
               "--by", "lang", "--out", cmp_html], work, env)
    cmp_ok = mc.returncode == 0 and os.path.exists(cmp_html)
    studio_ok = ts.returncode == 0 and rs.returncode == 0 and mb.returncode == 0 and cmp_ok
    result["steps"]["studio_e2e"] = {"task_stress_rc": ts.returncode, "redact_rc": rs.returncode,
                                     "compare_rc": mc.returncode, "ok": studio_ok}
    if not studio_ok:
        result["error"] = "studio_e2e_failed"; result["stderr"] = (mc.stderr or ts.stderr)[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 5) packaged-fixture CLI: check_examples
    ce = _run([PY, "-m", "yuejian_tools.check_examples"], work, env)
    result["steps"]["check_examples"] = {"rc": ce.returncode, "ok": ce.returncode == 0}

    # 6) real CLI on EXTERNAL files from the installed copy
    ext = os.path.join(work, "ext")
    os.makedirs(ext, exist_ok=True)
    for name in ("examples.jsonl", "demo-a.jsonl", "demo-b.jsonl"):
        shutil.copy(os.path.join(DATA, name), os.path.join(ext, name))
    out_html = os.path.join(ext, "review.html")
    out_json = os.path.join(ext, "review.json")
    code = ("import yuejian_eval,sys;sys.exit(yuejian_eval.main())")
    cli = _run([PY, "-c", code,
                os.path.join(ext, "examples.jsonl"),
                "--predictions", os.path.join(ext, "demo-a.jsonl"),
                "--baseline", os.path.join(ext, "demo-b.jsonl"),
                "--html", out_html, "--report", out_json,
                "--report-format", "json", "--demo"], work, env)
    cli_ok = cli.returncode == 0 and os.path.exists(out_html) and os.path.exists(out_json)
    total = None
    if os.path.exists(out_json):
        with open(out_json, encoding="utf-8") as fh:
            total = json.load(fh).get("total")
    cli_ok = cli_ok and (total == 36)
    result["steps"]["external_cli"] = {"rc": cli.returncode, "total": total, "ok": cli_ok}
    if not cli_ok:
        result["error"] = "external_cli_failed"; result["stderr"] = cli.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 7) CLI --backend-config from the installed copy (registry backend, offline mock)
    cfg_path = os.path.join(ext, "backend_mock.json")
    with open(cfg_path, "w", encoding="utf-8") as fh:
        json.dump({"kind": "mock",
                   "default": {"status": "completed", "relation": "insufficient",
                               "evidence_ids": [], "spans": []}}, fh)
    out_be = os.path.join(ext, "backend_report.json")
    code2 = ("import yuejian_eval,sys;sys.exit(yuejian_eval.main())")
    be = _run([PY, "-c", code2, os.path.join(ext, "examples.jsonl"),
               "--backend-config", cfg_path, "--report", out_be], work, env)
    be_total = be_cov = None
    if os.path.exists(out_be):
        with open(out_be, encoding="utf-8") as fh:
            _rep = json.load(fh)
        be_total, be_cov = _rep.get("total"), _rep.get("coverage")
    backend_ok = be.returncode == 0 and be_total == 36 and be_cov == 1.0
    result["steps"]["backend_cli"] = {"rc": be.returncode, "total": be_total, "coverage": be_cov, "ok": backend_ok}
    if not backend_ok:
        result["error"] = "backend_cli_failed"; result["stderr"] = be.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 8) service_preflight gate from the installed copy: packaged demo config must ALL-PASS at .85/.20
    pf_cfg = os.path.join(site, "yuejian_tools", "data", "preflight_demo.json")
    pf_out = os.path.join(ext, "preflight_report.json")
    pf = _run([PY, "-m", "yuejian_tools.service_preflight", "--config", pf_cfg,
               "--min-acc", "0.85", "--min-coverage", "0.20", "--out", pf_out], work, env)
    pf_all = None
    if os.path.exists(pf_out):
        with open(pf_out, encoding="utf-8") as fh:
            pf_all = json.load(fh).get("all_pass")
    preflight_ok = pf.returncode == 0 and pf_all is True
    result["steps"]["preflight_cli"] = {"rc": pf.returncode, "all_pass": pf_all, "ok": preflight_ok}
    if not preflight_ok:
        result["error"] = "preflight_cli_failed"; result["stderr"] = pf.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 9) repro_audit from the installed copy: documented metrics must reproduce from packaged preds
    ra_spec = os.path.join(site, "yuejian_tools", "data", "repro_spec_demo.json")
    ra_out = os.path.join(ext, "repro_report.json")
    ra = _run([PY, "-m", "yuejian_tools.repro_audit", "--spec", ra_spec, "--out", ra_out], work, env)
    ra_all = None
    if os.path.exists(ra_out):
        with open(ra_out, encoding="utf-8") as fh:
            ra_all = json.load(fh).get("all_match")
    repro_ok = ra.returncode == 0 and ra_all is True
    result["steps"]["repro_audit_cli"] = {"rc": ra.returncode, "all_match": ra_all, "ok": repro_ok}
    if not repro_ok:
        result["error"] = "repro_audit_cli_failed"; result["stderr"] = ra.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 10) audit_data --shortcut-auto from the installed copy: derive cues via slot_features must RUN
    #     after install (not just import) — the r234 "installs but won't run" lesson.
    sa_data = os.path.join(ext, "sa_demo.jsonl")
    with open(sa_data, "w", encoding="utf-8") as fh:
        for r in ({"id": "1", "claim": "公司于2019年成立。", "evidence": "该公司于2020年正式成立。", "label": "refutes"},
                  {"id": "2", "claim": "公司于2019年成立。", "evidence": "该公司于2019年正式成立。", "label": "supports"},
                  {"id": "3", "claim": "活动于2018年举办。", "evidence": "该活动于2019年举办。", "label": "refutes"},
                  {"id": "4", "claim": "活动于2018年举办。", "evidence": "该活动于2018年举办。", "label": "supports"}):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    sa_out = os.path.join(ext, "shortcut_report.json")
    sa = _run([PY, "-m", "yuejian_tools.audit_data", "--data", sa_data,
               "--shortcut-auto", "--shortcut-out", sa_out], work, env)
    sa_rep = None
    if os.path.exists(sa_out):
        with open(sa_out, encoding="utf-8") as fh:
            sa_rep = json.load(fh)
    sa_ok = (sa.returncode == 0 and sa_rep is not None
             and sa_rep.get("auto_cues") and sa_rep.get("risk_fields") == ["num_mismatch"])
    result["steps"]["shortcut_auto_cli"] = {"rc": sa.returncode,
                                            "risk_fields": (sa_rep or {}).get("risk_fields"),
                                            "auto_cues": (sa_rep or {}).get("auto_cues"), "ok": bool(sa_ok)}
    if not sa_ok:
        result["error"] = "shortcut_auto_cli_failed"; result["stderr"] = sa.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 11) error_decomp from the installed copy: bucket share + fixable ceiling must RUN after install
    ed_data = os.path.join(ext, "ed_demo.jsonl")
    with open(ed_data, "w", encoding="utf-8") as fh:
        for r in ({"uid": "1", "gold": "refutes", "pred": "supports", "claim": "A公司于2019年成立", "evidence": "A公司于2020年成立"},
                  {"uid": "2", "gold": "refutes", "pred": "supports", "claim": "A公司于2019年成立", "evidence": "A公司于2021年成立"},
                  {"uid": "3", "gold": "supports", "pred": "supports", "claim": "B公司于2018年成立", "evidence": "B公司于2018年成立"}):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    ed_out = os.path.join(ext, "error_decomp_report.json")
    edr = _run([PY, "-m", "yuejian_tools.error_decomp", "--data", ed_data, "--out", ed_out], work, env)
    ed_rep = None
    if os.path.exists(ed_out):
        with open(ed_out, encoding="utf-8") as fh:
            ed_rep = json.load(fh)
    ed_ok = (edr.returncode == 0 and ed_rep is not None and ed_rep.get("n") == 3
             and ed_rep.get("total_errors") == 2
             and (ed_rep.get("top_bucket") or {}).get("bucket") == "refutes|high")
    result["steps"]["error_decomp_cli"] = {"rc": edr.returncode,
                                           "n": (ed_rep or {}).get("n"),
                                           "total_errors": (ed_rep or {}).get("total_errors"),
                                           "top_bucket": (ed_rep or {}).get("top_bucket", {}).get("bucket")
                                           if ed_rep else None, "ok": bool(ed_ok)}
    if not ed_ok:
        result["error"] = "error_decomp_cli_failed"; result["stderr"] = edr.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 12) ab_seeds from the installed copy: 3 runs per arm, paired McNemar + verdict must RUN and be right
    ab_files = {}
    for arm, wrong in (("A", 0), ("B", 12)):
        names = []
        for k in range(3):
            p = os.path.join(ext, "ab_%s%d.jsonl" % (arm, k))
            with open(p, "w", encoding="utf-8") as fh:
                for i in range(40):
                    pred = "refutes" if (arm == "B" and i < wrong) else "supports"
                    fh.write(json.dumps({"uid": str(i), "gold": "supports", "pred": pred}) + "\n")
            names.append(p)
        ab_files[arm] = names
    ab_out = os.path.join(ext, "ab_seeds_report.json")
    abr = _run([PY, "-m", "yuejian_tools.ab_seeds",
                "--arm", "A=" + ",".join(ab_files["A"]),
                "--arm", "B=" + ",".join(ab_files["B"]),
                "--json-out", ab_out], work, env)
    ab_rep = None
    if os.path.exists(ab_out):
        with open(ab_out, encoding="utf-8") as fh:
            ab_rep = json.load(fh)
    ab_pair = (ab_rep or {}).get("pairs", {}).get("A vs B", {})
    ab_ok = (abr.returncode == 0 and ab_rep is not None and ab_rep.get("n") == 40
             and ab_pair.get("mean_delta_pp") == -30.0 and ab_pair.get("verdict") == "significant")
    result["steps"]["ab_seeds_cli"] = {"rc": abr.returncode, "n": (ab_rep or {}).get("n"),
                                       "delta_pp": ab_pair.get("mean_delta_pp"),
                                       "verdict": ab_pair.get("verdict"), "ok": bool(ab_ok)}
    if not ab_ok:
        result["error"] = "ab_seeds_cli_failed"; result["stderr"] = abr.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 13) per_class_diag from the installed copy: probs dump -> per-class P/R/F1 + confusion + error flows must RUN
    pcd_data = os.path.join(ext, "pcd_demo.jsonl")
    with open(pcd_data, "w", encoding="utf-8") as fh:
        for r in ({"id": "a", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.6, 0.3, 0.1]},
                  {"id": "b", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.2, 0.3, 0.5]},
                  {"id": "c", "gold": "refutes", "order": ["supports", "refutes", "insufficient"], "probs": [0.1, 0.7, 0.2]},
                  {"id": "d", "gold": "insufficient", "order": ["supports", "refutes", "insufficient"], "probs": [0.1, 0.2, 0.7]}):
            fh.write(json.dumps(r) + "\n")
    pcd_out = os.path.join(ext, "per_class_diag_report.json")
    pcd = _run([PY, "-m", "yuejian_tools.per_class_diag", "--data", pcd_data, "--mode", "auto", "--out", pcd_out], work, env)
    pcd_rep = None
    if os.path.exists(pcd_out):
        with open(pcd_out, encoding="utf-8") as fh:
            pcd_rep = json.load(fh)
    pcd_ok = (pcd.returncode == 0 and pcd_rep is not None and pcd_rep.get("mode") == "3class"
              and pcd_rep.get("n") == 4 and pcd_rep.get("acc") == 0.75
              and (pcd_rep.get("error_flows") or [[None]])[0][:3] == ["supports", "insufficient", 1])
    result["steps"]["per_class_diag_cli"] = {"rc": pcd.returncode, "mode": (pcd_rep or {}).get("mode"),
                                             "n": (pcd_rep or {}).get("n"), "acc": (pcd_rep or {}).get("acc"),
                                             "ok": bool(pcd_ok)}
    if not pcd_ok:
        result["error"] = "per_class_diag_cli_failed"; result["stderr"] = pcd.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 14) g1_eval from the installed copy: probs dump -> 3class macro-F1/CI + gate + overlap must RUN
    g1_rows = [{"id": "a", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.6, 0.3, 0.1]},
               {"id": "b", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.2, 0.3, 0.5]},
               {"id": "c", "gold": "refutes", "order": ["supports", "refutes", "insufficient"], "probs": [0.1, 0.7, 0.2]},
               {"id": "d", "gold": "insufficient", "order": ["supports", "refutes", "insufficient"], "probs": [0.1, 0.2, 0.7]}]
    g1_data = os.path.join(ext, "g1_demo.jsonl")
    with open(g1_data, "w", encoding="utf-8") as fh:
        for r in g1_rows:
            fh.write(json.dumps(r) + "\n")
    g1_samp = os.path.join(ext, "g1_samples.jsonl")
    with open(g1_samp, "w", encoding="utf-8") as fh:
        for r in g1_rows:
            fh.write(json.dumps({"id": r["id"], "claim": "the claim " + r["id"]}) + "\n")
    g1_ref = os.path.join(ext, "g1_claims_ref.jsonl")
    with open(g1_ref, "w", encoding="utf-8") as fh:
        for c in ["the claim a", "unrelated ref"]:
            fh.write(json.dumps({"claim": c}) + "\n")
    g1_out = os.path.join(ext, "g1_report.json")
    g1 = _run([PY, "-m", "yuejian_tools.g1_eval", "--data", g1_data, "--samples", g1_samp,
               "--overlap-ref", g1_ref, "--gate", "0.6", "--out", g1_out], work, env)
    g1_rep = None
    if os.path.exists(g1_out):
        with open(g1_out, encoding="utf-8") as fh:
            g1_rep = json.load(fh)
    g1_ok = (g1.returncode == 0 and g1_rep is not None and g1_rep.get("n") == 4
             and g1_rep.get("accuracy") == 0.75 and (g1_rep.get("gate") or {}).get("coverage") == 0.75
             and (g1_rep.get("overlap") or {}).get("exact_dup", 0) >= 1)
    result["steps"]["g1_eval_cli"] = {"rc": g1.returncode, "n": (g1_rep or {}).get("n"),
                                       "acc": (g1_rep or {}).get("accuracy"),
                                       "gate_cov": ((g1_rep or {}).get("gate") or {}).get("coverage"),
                                       "ok": bool(g1_ok)}
    if not g1_ok:
        result["error"] = "g1_eval_cli_failed"; result["stderr"] = g1.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    # 15) api_backend from the installed copy: OpenAI-compatible adapter renders requests offline (--dry-run, no network),
    #     across zh/en/yue rows -> proves the "bring your own API model" interface ships and runs.
    api_rows = os.path.join(ext, "api_rows.jsonl")
    with open(api_rows, "w", encoding="utf-8") as fh:
        for r in ({"id": "a1", "lang": "zh", "question": "公司营收是否增长15%？", "evidence": [{"id": "E1", "text": "增长15%"}]},
                  {"id": "a2", "lang": "en", "question": "Is the device online?", "evidence": "system online"},
                  {"id": "a3", "lang": "yue", "question": "呢款藥會唔會眼瞓？", "evidence": "會引起眼瞓"}):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    api_cfg = os.path.join(ext, "api_cfg.json")
    with open(api_cfg, "w", encoding="utf-8") as fh:
        json.dump({"base_url": "https://api.invalid/v1/chat/completions", "model": "demo-model",
                   "api_key_env": "DEMO_KEY_NOT_SET", "labels": ["supports", "refutes", "insufficient"]}, fh)
    api_preds = os.path.join(ext, "api_preds.jsonl")
    api_rep_p = os.path.join(ext, "api_rep.json")
    apir = _run([PY, "-m", "yuejian_tools.api_backend", "--config", api_cfg, "--rows", api_rows,
                 "--out", api_preds, "--json-out", api_rep_p, "--dry-run"], work, env)
    api_rep = None
    if os.path.exists(api_rep_p):
        with open(api_rep_p, encoding="utf-8") as fh:
            api_rep = json.load(fh)
    api_pred_rows = []
    if os.path.exists(api_preds):
        with open(api_preds, encoding="utf-8") as fh:
            api_pred_rows = [json.loads(x) for x in fh if x.strip()]
    api_ok = (apir.returncode == 0 and api_rep is not None and api_rep.get("n") == 3
              and api_rep.get("ok") == 3 and api_rep.get("dry_run") is True
              and api_rep.get("model") == "demo-model"
              and len(api_pred_rows) == 3 and all(r.get("dry_run") and r.get("ok") and r.get("raw") for r in api_pred_rows))
    result["steps"]["api_backend_dryrun"] = {"rc": apir.returncode, "n": (api_rep or {}).get("n"),
                                             "ok": (api_rep or {}).get("ok"), "dry_run": (api_rep or {}).get("dry_run"),
                                             "ok_flag": bool(api_ok)}
    if not api_ok:
        result["error"] = "api_backend_dryrun_failed"; result["stderr"] = apir.stderr[-1500:]; print(json.dumps(result, ensure_ascii=False)); return 1

    result["ok"] = all(s.get("ok", s.get("rc") == 0) for s in result["steps"].values())
    print(json.dumps(result, ensure_ascii=False))
    shutil.rmtree(work, ignore_errors=True)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
