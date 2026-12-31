# -*- coding: utf-8 -*-
"""Product feature catalog and preservation audit.

The catalog is deliberately data-driven: every ``agent/*.py`` and ``tools/*.py``
file receives exactly one category/status entry.  The product UI exposes only a
small core surface, while professional, foundation and experimental modules are
preserved and remain callable through their existing interfaces.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
AGENT_DIR = REPO_ROOT / "agent"
TOOLS_DIR = REPO_ROOT / "tools"
CATALOG_JSON = REPO_ROOT / "docs" / "FEATURE_CATALOG.json"

VALID_CATEGORIES = ("core", "professional", "foundation", "experimental")
VALID_STATUSES = ("stable", "beta", "experimental", "evidence-only")

# Product-facing core modules.  Everything here is preserved as an interface.
CORE_AGENT = {
    "acceptance.py", "compare_runner.py", "config_store.py", "dashboard.py",
    "data_quality.py", "data_quality_runner.py", "diagnose.py", "executor.py",
    "experiment_memory.py", "generic_eval.py", "memory_store.py", "model_registry.py",
    "orchestrator.py", "planner.py", "report.py", "span_runner.py",
    "studio_server.py", "studio_ui.py", "task_parser.py", "task_wizard.py",
    "visual_report.py", "workbench.py", "model_diagnostics.py",
    "data_diagnostics.py", "data_versions.py", "reliability_eval.py",
}

PROFESSIONAL_AGENT = {
    "p10_image_eval.py", "p10_image_report.py", "p10_nlp_data.py", "p10_nlp_report.py",
    "p10_03_resource_audit.py", "p10_06_smoke.py", "p10_sync_manifest.py",
    "p11_license_audit.py", "pointcloud_eval.py", "pointcloud_registration.py",
}

EXPERIMENTAL_AGENT = {
    "p10_auto_diagnose.py", "p10_final_report.py", "p9_diagnostics.py",
    "p9_external.py", "research_advice.py", "research_diagnose.py", "trial.py",
}

# Tools are mostly research/engineering assets.  Only a small subset is part of
# the product surface; the rest remains runnable by its existing CLI.
CORE_TOOLS = {
    "studio_rc7.py", "studio_server.py", "studio_ui_v7.py", "studio_workbench.py",
    "api_backend.py", "service_pipeline.py", "service_config.py",
}

PROFESSIONAL_TOOLS = {
    "span_calib.py", "span_dump.py", "span_eval.py", "span_route.py", "span_service.py",
    "span_evid_stress.py", "slot_num.py", "slot_features.py", "record_select.py",
    "service_preflight.py", "service_select_judge.py", "quality_route.py",
    "prior_adjust.py", "rule_select.py", "gate_fit.py", "calib_auto.py",
    "calib_check.py", "calib_policy.py", "calib_report.py", "calib_service.py",
    "lang_calib.py", "lang_report.py", "make_stress_pairs.py", "stress_build.py",
    "stress_kit.py", "stress_report.py", "evidence_stress.py", "rel_evid_stress.py",
    "robust_screen.py", "error_anatomy.py", "error_attrib.py", "error_decomp.py",
    "per_class_diag.py", "difficulty.py", "paired_test.py", "compare_models.py",
    "model_compare_report.py", "review_pack.py", "human_loop.py",
}

FOUNDATION_TOOLS = {
    "acceptance.py", "aggregate.py", "aggregate_audit.py", "bundle.py",
    "check_examples.py", "pr_metrics.py", "quickstart_check.py", "redact.py",
    "repro_audit.py", "smoke_ci.py", "version_regression.py", "build_showcase.py",
    "demo.py", "gen_studio_demo.py", "gen_report_demo.py", "gen_compose_demo.py",
    "gen_judge_eval.py", "pilot_pack.py", "ui_click_acceptance.py",
}


def _status(category):
    return {"core": "stable", "professional": "beta",
            "foundation": "stable", "experimental": "experimental"}[category]


def _category_for(rel_path, name):
    if rel_path.startswith("agent/"):
        if name in CORE_AGENT:
            return "core"
        if name in PROFESSIONAL_AGENT:
            return "professional"
        if name in EXPERIMENTAL_AGENT:
            return "experimental"
        return "foundation"
    if name in CORE_TOOLS:
        return "core"
    if name in PROFESSIONAL_TOOLS:
        return "professional"
    if name in FOUNDATION_TOOLS:
        return "foundation"
    return "experimental"


def _entry(rel_path, name, category):
    return {
        "path": rel_path.replace(os.sep, "/"),
        "name": name[:-3] if name.endswith(".py") else name,
        "category": category,
        "status": _status(category),
        "preserved": True,
        "ui_exposed": category == "core",
        "notes": "existing module preserved; do not delete or rename without a compatibility shim",
    }


def build_catalog():
    entries = []
    for base, prefix in ((AGENT_DIR, "agent"), (TOOLS_DIR, "tools")):
        for path in sorted(base.glob("*.py")):
            if path.name.startswith("__"):
                continue
            rel = "%s/%s" % (prefix, path.name)
            entries.append(_entry(rel, path.name, _category_for(rel, path.name)))
    return {
        "schema": "yuejian.feature_catalog.v1",
        "version": "1.0.0b1",
        "generated_from": ["agent/*.py", "tools/*.py"],
        "categories": list(VALID_CATEGORIES),
        "statuses": list(VALID_STATUSES),
        "entries": entries,
    }


def audit(catalog=None):
    catalog = catalog or build_catalog()
    entries = catalog.get("entries") or []
    errors = []
    seen = set()
    for entry in entries:
        path = entry.get("path")
        if not path:
            errors.append("entry missing path")
            continue
        if path in seen:
            errors.append("duplicate entry: %s" % path)
        seen.add(path)
        if entry.get("category") not in VALID_CATEGORIES:
            errors.append("invalid category for %s" % path)
        if entry.get("status") not in VALID_STATUSES:
            errors.append("invalid status for %s" % path)
        if not (REPO_ROOT / path).is_file():
            errors.append("missing file: %s" % path)
    expected = set()
    for base, prefix in ((AGENT_DIR, "agent"), (TOOLS_DIR, "tools")):
        for path in base.glob("*.py"):
            if not path.name.startswith("__"):
                expected.add("%s/%s" % (prefix, path.name))
    missing = sorted(expected - seen)
    extra = sorted(seen - expected)
    if missing:
        errors.append("uncatalogued files: %s" % ", ".join(missing))
    if extra:
        errors.append("catalog entries without files: %s" % ", ".join(extra))
    return {"schema": "yuejian.feature_catalog_audit.v1", "ok": not errors,
            "errors": errors, "n_entries": len(entries),
            "n_files": len(expected)}


def summary(catalog=None):
    catalog = catalog or build_catalog()
    counts = {}
    for entry in catalog.get("entries") or []:
        counts[entry["category"]] = counts.get(entry["category"], 0) + 1
    return {"total": len(catalog.get("entries") or []), "categories": counts,
            "audit": audit(catalog)}


def write_catalog(path=None):
    path = Path(path) if path else CATALOG_JSON
    path.parent.mkdir(parents=True, exist_ok=True)
    data = build_catalog()
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return str(path)


def load_catalog(path=None):
    path = Path(path) if path else CATALOG_JSON
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
