# -*- coding: utf-8 -*-
"""P10-06 first-use smoke checks over the existing 14-page Studio.

No new Studio page is added.  The smoke checks the existing page contract, all
wizard tasks, templates, and a real field-mapping call on the local HateXplain
fixture.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from agent.studio_ui import STUDIO_HTML
from agent.task_wizard import FIELD_CANDIDATES, METRIC_DEFAULTS, WIZARD_TASKS, build_wizard

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "P10_AGENT_0.7.0_20261230"


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build():
    pages = re.findall(r'data-page="([^"]+)"', STUDIO_HTML)
    page_ids = ["page-" + p for p in pages]
    page_sections = [p for p in page_ids if ('id="%s"' % p) in STUDIO_HTML]
    wizard_options = re.findall(r'<option value="([^"]+)">', STUDIO_HTML)
    templates = {}
    for path in sorted((DOC / "templates").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        task = data.get("task") or path.stem
        fields = data.get("fields") or {}
        allowed = set(FIELD_CANDIDATES.get(task, {})) | {"id"}
        if task == "nli":
            # The generic template uses source column names text/context and maps
            # them to premise/hypothesis through its field dictionary.
            allowed |= {"text", "context"}
        missing_in_contract = [k for k in fields if k not in allowed]
        templates[task] = {
            "path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "sha256": _sha(path),
            "fields": sorted(fields),
            "unsupported_fields": missing_in_contract,
        }
    fixture = ROOT / "examples" / "p10_nlp" / "hatexplain.jsonl"
    wizard = build_wizard(str(fixture), task="text_classification")
    checks = {
        "page_count_14": len(pages) == 14 and len(page_sections) == 14,
        "wizard_task_count_9": len(WIZARD_TASKS) == 9,
        "wizard_options_cover_all_tasks": all(
            ('value="%s"' % task) in STUDIO_HTML for task in WIZARD_TASKS),
        "templates_cover_text_nli_image_pointcloud": all(
            t in templates for t in ("text_classification", "nli", "image_anomaly", "pointcloud_registration")),
        "templates_have_known_fields": all(not v["unsupported_fields"] for v in templates.values()),
        "text_fixture_field_mapping": wizard.get("ok") is True and not wizard.get("missing_fields"),
        "metric_defaults_cover_plugins": all(METRIC_DEFAULTS.get(t) for t in WIZARD_TASKS),
        "error_help_codes_present": all(code in STUDIO_HTML for code in (
            "MISSING_LABEL", "NO_MASK", "MODEL_TASK_MISMATCH",
            "PATH_OUTSIDE_ALLOWED_ROOTS", "BLOCKED_REAL_DATA")),
    }
    first_use_flow = [
        {"step": "install", "evidence": "P10_07_INSTALL.json"},
        {"step": "project", "evidence": "home page and recent-projects link"},
        {"step": "data", "evidence": "datasets page + field mapping"},
        {"step": "model_or_prediction", "evidence": "models page + precomputed adapter templates"},
        {"step": "task_inference", "evidence": "WIZARD_TASKS and wizard dropdown"},
        {"step": "metrics", "evidence": "METRIC_DEFAULTS and metric plugin mapping"},
        {"step": "execute", "evidence": "plan/running pages"},
        {"step": "errors", "evidence": "error help codes"},
        {"step": "report", "evidence": "export page"},
    ]
    payload = {
        "schema": "yuejian.p10_06_first_use_smoke.v1",
        "generated_at": "2026-12-30",
        "studio_html_sha256": _sha(ROOT / "agent" / "studio_ui.py"),
        "pages": pages,
        "page_count": len(pages),
        "page_sections_found": page_sections,
        "wizard_tasks": list(WIZARD_TASKS),
        "wizard_options": sorted(set(wizard_options)),
        "templates": templates,
        "checks": checks,
        "first_use_flow": first_use_flow,
        "status": "PASS" if all(checks.values()) else "FAIL",
        "notes": [
            "No new page was added; the 14-page contract is preserved.",
            "The wizard dropdown now exposes text classification, NLI, image anomaly and point-cloud registration in addition to the original five tasks.",
            "The field-mapping check uses the real local HateXplain fixture; no dataset is fabricated.",
        ],
    }
    out = DOC / "P10_06_FIRST_USE_SMOKE.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(out), "status": payload["status"], "pages": len(pages),
                      "wizard_tasks": len(WIZARD_TASKS), "checks": checks}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
