# -*- coding: utf-8 -*-
"""Command-line workbench for the Evaluation Agent."""
from __future__ import annotations

import argparse
import json
import os
import sys

from .contracts import AgentError
from .config import load_config
from .acceptance import write_acceptance
from .dashboard import write_dashboard
from .diagnose import diagnose_relation_report, diagnose_span_predictions, compare_reports
from .executor import execute, plan_run
from .experiment_memory import (load_records, memory_path, query_records,
                                summarize_records, write_dashboard as write_memory_dashboard)
from .generic_eval import run_task as run_generic_task
from .research_diagnose import (compare_models, error_by_category, false_alarm_audit,
                                false_alarm_miss_audit, fpr_operating_points, load_jsonl,
                                protocol_audit, span_boundary_audit,
                                cross_language_delta, evidence_sufficiency_audit,
                                paired_net_repair, error_clusters, contamination_audit)
from .safety import assert_metric_schema, safety_manifest
from .model_registry import list_models
from .orchestrator import load_state, request_control, run_pipeline
from .planner import plan_multi_models, plan_task, planner_status, replan
from .report import write_report
from .research_advice import suggestions_for_records, to_markdown as advice_markdown
from .replanner import propose_next
from .task_parser import parse_task
from .trial import load_packet, score_responses, write_score
from .workbench import build_workbench, to_markdown


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _dump(obj, path=None):
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    if path:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text + "\n")
    print(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description="YueJian Evaluation Agent workbench")
    ap.add_argument("--version", action="version", version="yuejian-agent 0.8.0")
    sub = ap.add_subparsers(dest="cmd", required=False)

    sub.add_parser("models", help="list allow-listed models")

    dp = sub.add_parser("dataset-profile", help="describe dataset fields and task compatibility")
    dp.add_argument("dataset", help="configured alias or local JSONL/JSON/CSV path")
    dp.add_argument("--out")

    md = sub.add_parser("models-config", help="show compatible models for a task")
    md.add_argument("--task", default="relation_eval")
    md.add_argument("--out")

    p = sub.add_parser("plan", help="natural language -> TaskSpec")
    p.add_argument("text")
    p.add_argument("--out")
    p.add_argument("--planner", choices=("auto", "rule", "llm", "local_llm", "compatible_api"), default="auto")

    p = sub.add_parser("planner", help="show planner backend status (LLM is not claimed unless verified)")
    p.add_argument("--planner", choices=("auto", "rule", "llm", "local_llm", "compatible_api"), default="auto")

    p = sub.add_parser("memory", help="append-only experiment memory over real run artifacts")
    ms = p.add_subparsers(dest="memory_cmd", required=True)
    ml = ms.add_parser("list", help="list records")
    ml.add_argument("--task")
    ml.add_argument("--model")
    ml.add_argument("--dataset")
    ml.add_argument("--status")
    ml.add_argument("--limit", type=int, default=50)
    ml.add_argument("--out")
    msum = ms.add_parser("summary", help="aggregate real metrics by a field")
    msum.add_argument("--group-by", default="model_id")
    msum.add_argument("--out")
    md = ms.add_parser("dashboard", help="write a standalone HTML memory dashboard")
    md.add_argument("--out", required=True)
    md.add_argument("--title", default="Evaluation Agent Experiment Memory")
    ma = ms.add_parser("advice", help="deterministic research suggestions from real records")
    ma.add_argument("--model")
    ma.add_argument("--out")
    mv = ms.add_parser("v2-search", help="project-isolated v2 memory search")
    mv.add_argument("--project", required=True)
    mv.add_argument("--q")
    mv.add_argument("--task")
    mv.add_argument("--model")
    mv.add_argument("--dataset")
    mv.add_argument("--status")
    mv.add_argument("--tag", action="append", default=[])
    mv.add_argument("--limit", type=int, default=50)
    mv.add_argument("--out")
    mn = ms.add_parser("v2-note", help="append a note to a v2 memory record")
    mn.add_argument("--project", required=True)
    mn.add_argument("--record-id", required=True)
    mn.add_argument("--text", required=True)
    mr = ms.add_parser("v2-resume", help="show a safe resume draft from a v2 record")
    mr.add_argument("--project", required=True)
    mr.add_argument("--record-id", required=True)
    me = ms.add_parser("v2-export", help="export project v2 memory")
    me.add_argument("--project", required=True)
    me.add_argument("--out", required=True)

    p = sub.add_parser("plan-multi", help="plan multiple configured models over one dataset")
    p.add_argument("text")
    p.add_argument("--models", required=True, help="comma-separated configured aliases")
    p.add_argument("--dataset", required=True)
    p.add_argument("--task", choices=("relation_eval", "span_eval"), default="relation_eval")
    p.add_argument("--out")

    p = sub.add_parser("run", help="execute a TaskSpec (requires --confirm)")
    p.add_argument("--spec", required=True)
    p.add_argument("--run-dir", required=True)
    p.add_argument("--confirm", action="store_true")

    p = sub.add_parser("diagnose", help="diagnose a real report")
    p.add_argument("--report", required=True)
    p.add_argument("--samples")
    p.add_argument("--out")

    p = sub.add_parser("diagnose-span", help="diagnose gold/pred span JSONL")
    p.add_argument("--gold", required=True)
    p.add_argument("--pred", required=True)
    p.add_argument("--out")

    p = sub.add_parser("report", help="render markdown from a run directory")
    p.add_argument("--run-dir", required=True)

    p = sub.add_parser("compare", help="compare two report JSONs")
    p.add_argument("pairs", nargs="+", help="name=report.json")
    p.add_argument("--out")

    p = sub.add_parser("workbench", help="summarize several run directories")
    p.add_argument("run_dirs", nargs="+")
    p.add_argument("--out")

    p = sub.add_parser("dashboard", help="render a self-contained HTML dashboard")
    p.add_argument("run_dirs", nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--title", default="YueJian Evaluation Agent Workbench")

    p = sub.add_parser("acceptance", help="check run artifacts and provenance")
    p.add_argument("run_dirs", nargs="+")
    p.add_argument("--out", required=True)

    p = sub.add_parser("pipeline", help="run the full eval -> diagnose -> report -> acceptance loop")
    p.add_argument("--spec", required=True)
    p.add_argument("--run-dir", required=True)
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--max-attempts", type=int, default=2)
    p.add_argument("--max-steps", type=int, default=20)
    p.add_argument("--resume", action="store_true")

    p = sub.add_parser("pipeline-status", help="read pipeline state")
    p.add_argument("--state", required=True)

    p = sub.add_parser("pipeline-control", help="request pause/cancel on a pipeline state")
    p.add_argument("--state", required=True)
    p.add_argument("--action", choices=("pause", "cancel"), required=True)

    p = sub.add_parser("generic-eval", help="run a config-driven generic classification/character-span task")
    p.add_argument("--config", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--out")
    p.add_argument("--confirm", action="store_true")

    p = sub.add_parser("pointcloud-run", help="run real PCD/PLY ICP or FPFH+RANSAC registration (CPU)")
    p.add_argument("--manifest", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--method", choices=("icp", "fpfh_ransac"), default="fpfh_ransac")
    p.add_argument("--voxel-size", type=float, default=0.05)
    p.add_argument("--max-correspondence-distance", type=float, default=0.075)
    p.add_argument("--max-iter", type=int, default=40000)
    p.add_argument("--max-pairs", type=int, default=0)
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("manifest-validate", help="validate a unified text/image/point-cloud task manifest")
    p.add_argument("--manifest", required=True)
    p.add_argument("--out")

    p = sub.add_parser("visual-report", help="render a self-contained HTML report from metrics JSON")
    p.add_argument("--metrics", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--image", action="append", default=[])
    p.add_argument("--title")

    p = sub.add_parser("research-diagnose", help="traceable paired/protocol/false-alarm/FPR diagnostics")
    p.add_argument("--mode", choices=("paired", "protocol", "false-alarm", "fpr", "category",
                                      "false-alarm-miss", "span-boundary", "cross-language",
                                      "evidence-sufficiency", "paired-net", "error-clusters",
                                      "contamination"), required=True)
    p.add_argument("--models", action="append", default=[], help="name=path.jsonl for paired mode")
    p.add_argument("--config", help="JSON mapping of model->config for protocol mode")
    p.add_argument("--rows", help="JSONL rows for false-alarm, category, or boundary mode")
    p.add_argument("--eval", action="append", default=[], help="eval JSONL for contamination mode")
    p.add_argument("--train", help="train JSONL for contamination mode")
    p.add_argument("--category-key", help="row field used to group category mode")
    p.add_argument("--out", required=True)

    p = sub.add_parser("safety-check", help="print frozen metric and rollback safety manifest")
    p.add_argument("--out", required=True)
    p.add_argument("--metrics", help="optional metrics.json to check")
    p.add_argument("--kind", choices=("relation", "span", "generic_classification", "generic_character_span"))

    p = sub.add_parser("trial", help="validate or score a real human-trial packet")
    trial_sub = p.add_subparsers(dest="trial_cmd", required=True)
    tp = trial_sub.add_parser("validate", help="validate packet structure")
    tp.add_argument("--packet", required=True)
    tp = trial_sub.add_parser("score", help="score completed human responses")
    tp.add_argument("--packet", required=True)
    tp.add_argument("--responses", required=True)
    tp.add_argument("--out", required=True)

    p = sub.add_parser("plugins", help="list, validate or load a hash-checked external plugin")
    ps = p.add_subparsers(dest="plugins_cmd", required=True)
    ps.add_parser("list", help="list built-in plugins")
    ps.add_parser("validate", help="validate built-in plugin contracts")
    pl = ps.add_parser("load", help="load one approved external plugin")
    pl.add_argument("--module", required=True)
    pl.add_argument("--allowed-root", action="append", default=[])
    pl.add_argument("--sha256", required=True)
    pl.add_argument("--kind", choices=("task", "dataset", "model", "metric", "diagnostic", "report"))
    pl.add_argument("--class-name", default="Plugin")
    pl.add_argument("--allow-exec", action="store_true",
                    help="explicitly authorize running this plugin in a worker process")
    pl.add_argument("--trust-store", default=None)
    pl.add_argument("--timeout-seconds", type=float, default=None)
    pl.add_argument("--memory-mb", type=int, default=None)
    pl.add_argument("--allow-network", action="store_true")
    pl.add_argument("--out")

    p = sub.add_parser("doctor", help="first-use diagnostics: frozen engine, plugins, optional deps")
    p.add_argument("--out")

    p = sub.add_parser("benchmark-multiturn", help="run the P11 multi-turn rule/auto comparison")
    p.add_argument("--cases", default="examples/p11_multiturn/P11_MULTITURN_12.json")
    p.add_argument("--config")
    p.add_argument("--out")

    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 0
    try:
        if a.cmd == "models":
            _dump(list_models())
            return 0
        if a.cmd == "models-config":
            cfg = load_config()
            out = [{"alias": k, "task": v.get("task"), "family": v.get("family"),
                    "authorized": bool((v.get("authorization") or {}).get("approved"))}
                   for k, v in sorted((cfg.get("models") or {}).items())
                   if not a.task or v.get("task") in (None, a.task)]
            _dump(out, a.out)
            return 0
        if a.cmd == "dataset-profile":
            from .dataset_profile import profile_dataset
            cfg = load_config()
            _dump(profile_dataset(a.dataset, cfg), a.out)
            return 0
        if a.cmd == "plan":
            spec = plan_task(a.text, planner=a.planner)
            if a.out:
                _dump(spec, a.out)
            else:
                _dump(spec)
            return 0
        if a.cmd == "planner":
            _dump(planner_status(a.planner))
            return 0
        if a.cmd == "memory":
            cfg = load_config()
            if a.memory_cmd.startswith("v2-"):
                from .memory_store import MemoryStore
                store = MemoryStore(cfg.get("runs_root"), a.project)
                if a.memory_cmd == "v2-search":
                    records = store.search(keyword=a.q, task=a.task, model=a.model,
                                           dataset=a.dataset, status=a.status,
                                           tags=a.tag, limit=a.limit)
                    _dump({"project": store.project, "memory": store.path,
                           "n": len(records), "records": records}, a.out)
                elif a.memory_cmd == "v2-note":
                    store.add_note(a.record_id, a.text)
                    _dump({"ok": True, "record_id": a.record_id})
                elif a.memory_cmd == "v2-resume":
                    _dump(store.resume_plan(a.record_id))
                else:
                    _dump(store.export(a.out), a.out)
                return 0
            records = load_records(memory_path(cfg.get("runs_root")))
            if a.memory_cmd == "list":
                rows = query_records(records, task=a.task, model=a.model, dataset=a.dataset,
                                     status=a.status, limit=a.limit)
                _dump({"memory": memory_path(cfg.get("runs_root")), "n": len(rows), "records": rows}, a.out)
            elif a.memory_cmd == "summary":
                _dump({"n": len(records), "group_by": a.group_by,
                       "groups": summarize_records(records, group_by=a.group_by)}, a.out)
            elif a.memory_cmd == "advice":
                report = suggestions_for_records(records, model_id=a.model)
                if a.out:
                    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                        fh.write(advice_markdown(report))
                    print(json.dumps({"advice": a.out, "model": a.model}, ensure_ascii=False, indent=2))
                else:
                    _dump(report)
            else:
                out = write_memory_dashboard(records, a.out, title=a.title)
                print(json.dumps({"dashboard": out, "n": len(records)}, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "plan-multi":
            plan = plan_multi_models(a.text, a.models.split(","), a.dataset, a.task)
            _dump(plan, a.out)
            return 0
        if a.cmd == "run":
            spec = _load(a.spec)
            if not a.confirm:
                record = plan_run(spec, a.run_dir)
                print(json.dumps({"dry_run": True, "commands": record["commands"],
                                  "run_dir": a.run_dir}, ensure_ascii=False, indent=2))
                return 0
            record = execute(spec, a.run_dir, confirm=True)
            _dump(record)
            return 0 if record["status"] == "completed" else 1
        if a.cmd == "diagnose":
            diag = diagnose_relation_report(a.report, a.samples)
            _dump(diag, a.out)
            return 0
        if a.cmd == "diagnose-span":
            diag = diagnose_span_predictions(a.gold, a.pred)
            _dump(diag, a.out)
            return 0
        if a.cmd == "report":
            run = _load(os.path.join(a.run_dir, "run.json"))
            diag_path = os.path.join(a.run_dir, "diagnosis.json")
            if not os.path.isfile(diag_path):
                diag_path = os.path.join(a.run_dir, "span_diagnosis.json")
            diag = _load(diag_path) if os.path.isfile(diag_path) else None
            out = os.path.join(a.run_dir, "agent_report.md")
            write_report(run, diag, out)
            print(json.dumps({"report": out, "next": propose_next(run, diag)}, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "compare":
            pairs = {}
            for item in a.pairs:
                if "=" not in item:
                    raise AgentError("compare argument must be name=report.json")
                name, path = item.split("=", 1)
                pairs[name] = path
            _dump(compare_reports(pairs), a.out)
            return 0
        if a.cmd == "workbench":
            wb = build_workbench(a.run_dirs)
            md = to_markdown(wb)
            if a.out:
                os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
                with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(md)
            print(md)
            return 0
        if a.cmd == "dashboard":
            out = write_dashboard(a.run_dirs, a.out, title=a.title)
            print(json.dumps({"dashboard": out, "runs": len(a.run_dirs)}, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "acceptance":
            data = write_acceptance(a.run_dirs, a.out)
            print(json.dumps({"acceptance": a.out, "ok": data["ok"],
                              "passed": data["n_passed"], "failed": data["n_failed"]},
                             ensure_ascii=False, indent=2))
            return 0 if data["ok"] else 1
        if a.cmd == "pipeline":
            spec = _load(a.spec)
            state = run_pipeline(spec, a.run_dir, confirm=a.confirm, max_attempts=a.max_attempts,
                                 max_steps=a.max_steps, resume=a.resume)
            _dump(state)
            return 0 if state.get("status") == "completed" else 1
        if a.cmd == "generic-eval":
            record = run_generic_task(a.config, a.task, out_dir=a.out, confirm=a.confirm)
            _dump(record)
            return 0 if record.get("status") == "completed" else 1
        if a.cmd == "pointcloud-run":
            from .pointcloud_eval import run_manifest
            result = run_manifest(a.manifest, a.out, method=a.method, voxel_size=a.voxel_size,
                                  max_correspondence_distance=a.max_correspondence_distance,
                                  max_iter=a.max_iter, max_pairs=a.max_pairs, force=a.force)
            _dump({k: result.get(k) for k in ("status", "n_expected_pairs", "n_processed_pairs",
                                              "metrics", "visual_html", "reason")})
            return 0 if result.get("status") == "PASS" else 2
        if a.cmd == "manifest-validate":
            from .task_manifest import load_manifest
            _dump({"ok": True, "manifest": load_manifest(a.manifest)}, a.out)
            return 0
        if a.cmd == "visual-report":
            from .visual_report import write_visual_report
            metrics = _load(a.metrics)
            payload = {"metrics": metrics if isinstance(metrics, dict) else {},
                       "images": a.image, "title": a.title}
            _dump({"out": write_visual_report(payload, a.out, title=a.title)})
            return 0
        if a.cmd == "research-diagnose":
            if a.mode == "paired":
                model_rows = {}
                for item in a.models:
                    if "=" not in item:
                        raise AgentError("--models must be name=path.jsonl")
                    name, path = item.split("=", 1)
                    model_rows[name] = load_jsonl(path)
                result = compare_models(model_rows)
            elif a.mode == "protocol":
                result = protocol_audit(_load(a.config))
            elif a.mode == "false-alarm":
                result = false_alarm_audit(load_jsonl(a.rows))
            elif a.mode == "category":
                result = error_by_category(load_jsonl(a.rows), category_key=a.category_key)
            elif a.mode == "false-alarm-miss":
                result = false_alarm_miss_audit(load_jsonl(a.rows))
            elif a.mode == "span-boundary":
                result = span_boundary_audit(load_jsonl(a.rows))
            elif a.mode == "cross-language":
                result = cross_language_delta(load_jsonl(a.rows))
            elif a.mode == "evidence-sufficiency":
                result = evidence_sufficiency_audit(load_jsonl(a.rows))
            elif a.mode == "paired-net":
                model_rows = {}
                for item in a.models:
                    if "=" not in item:
                        raise AgentError("--models must be name=path.jsonl")
                    name, path = item.split("=", 1)
                    model_rows[name] = load_jsonl(path)
                result = paired_net_repair(model_rows)
            elif a.mode == "error-clusters":
                result = error_clusters(load_jsonl(a.rows))
            elif a.mode == "contamination":
                if not a.train or not a.eval:
                    raise AgentError("contamination requires --train and at least one --eval")
                result = contamination_audit(a.train, a.eval)
            else:
                result = fpr_operating_points(load_jsonl(a.rows))
            _dump(result, a.out)
            return 0
        if a.cmd == "safety-check":
            result = safety_manifest()
            if a.metrics:
                if not a.kind:
                    raise AgentError("safety-check --metrics requires --kind")
                assert_metric_schema(_load(a.metrics), a.kind)
                result["metrics_checked"] = {"path": a.metrics, "kind": a.kind, "ok": True}
            _dump(result, a.out)
            return 0
        if a.cmd == "pipeline-status":
            _dump(load_state(a.state))
            return 0
        if a.cmd == "pipeline-control":
            _dump(request_control(a.state, a.action))
            return 0
        if a.cmd == "plugins":
            from .plugins import default_registry
            from .plugins.external import load_external_plugin
            registry = default_registry()
            if a.plugins_cmd == "list":
                _dump({"plugins": registry.list(), "validation": registry.validate()}, a.out)
            elif a.plugins_cmd == "validate":
                _dump(registry.validate(), a.out)
            else:
                loaded = load_external_plugin(a.module, allowed_roots=a.allowed_root,
                                              approved_sha256=a.sha256,
                                              expected_kind=a.kind,
                                              class_name=a.class_name,
                                              register_into=registry,
                                              allow_execution=a.allow_exec,
                                              trust_store_path=a.trust_store,
                                              timeout_seconds=a.timeout_seconds,
                                              memory_mb=a.memory_mb,
                                              allow_network=a.allow_network)
                _dump({"loaded": loaded["manifest"], "sha256": loaded["sha256"],
                       "policy": loaded.get("policy"), "validation": registry.validate()}, a.out)
            return 0
        if a.cmd == "doctor":
            from .doctor import run_doctor
            _dump(run_doctor(), a.out)
            return 0
        if a.cmd == "benchmark-multiturn":
            from .multiturn import run_file
            cfg = _load(a.config) if a.config else load_config()
            _dump(run_file(a.cases, cfg=cfg, out_path=a.out), a.out)
            return 0
        if a.cmd == "trial":
            packet = load_packet(a.packet)
            if a.trial_cmd == "validate":
                print(json.dumps({"packet": a.packet, "valid": True,
                                  "cases": len(packet["cases"])}, ensure_ascii=False, indent=2))
                return 0
            responses = _load(a.responses)
            result = write_score(packet, responses, a.out)
            _dump(result, a.out)
            return 0
    except AgentError as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
