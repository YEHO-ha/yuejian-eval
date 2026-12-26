"""Capability card: a project's verified capabilities -> one self-contained offline HTML dashboard.

Composes report_html primitives so a reviewer/paper/competition gets a single reviewable page that
lists each claimed capability WITH its provenance, verification status and caveats -- and REFUSES to
silently present an unprovenanced "verified" claim (honest-reporting gate).

Manifest (JSON):
{
  "title": "YUEJIAN V9 capability card",
  "subtitle": "optional",
  "items": [
    {"name":"中文关系臂","task":"relation","metric":"acc","value":0.8371,
     "baseline":0.6246,"verified":true,"provenance":"r535 dev2, 3seed, McNemar p=1.8e-123",
     "caveat":"", "leakage":false},
    ...
  ]
}

API:
  build_card(manifest, require_provenance=True) -> dict spec+status
  render_card_html(manifest) -> str (self-contained HTML)
CLI:
  python -m yuejian_tools.capability_card --manifest card.json --out card.html [--spec-out s.json] [--allow-unverified]

Honesty gate: if any item has verified=true but empty provenance (and not --allow-unverified),
status becomes "blocked" and the CLI exits 1. Exit 2 if the manifest file is missing.
Torch-free, stdlib only.
"""
import argparse
import json

try:  # installed package
    from .report_html import write_report, render_report
except ImportError:  # source checkout / unittest
    try:
        from tools.report_html import write_report, render_report
    except ImportError:  # direct script
        from report_html import write_report, render_report


def _norm_item(it, warnings):
    name = str(it.get("name", "(unnamed)"))
    prov = it.get("provenance")
    prov = "" if prov is None else str(prov).strip()
    verified = it.get("verified")
    if not isinstance(verified, bool):
        warnings.append("%s: verified 非 bool，按 False 处理" % name)
        verified = False
    if not prov:
        warnings.append("%s: 缺 provenance（无可追溯来源）" % name)
    val = it.get("value")
    if not isinstance(val, (int, float)) or isinstance(val, bool):
        warnings.append("%s: value 非数值" % name)
    return {
        "name": name,
        "task": str(it.get("task", "")),
        "metric": str(it.get("metric", "")),
        "value": val,
        "baseline": it.get("baseline"),
        "verified": verified,
        "provenance": prov,
        "caveat": str(it.get("caveat", "") or ""),
        "leakage": bool(it.get("leakage", False)),
    }


def build_card(manifest, require_provenance=True):
    warnings = []
    items = [_norm_item(it, warnings) for it in (manifest.get("items") or [])]
    n = len(items)
    n_unverified = sum(1 for x in items if not x["verified"])
    n_missing_prov = sum(1 for x in items if not x["provenance"])
    n_leak = sum(1 for x in items if x["leakage"])
    blocked = require_provenance and any(
        x["verified"] and not x["provenance"] for x in items
    )

    # Summary block
    summary = ("共 %d 项能力；已验证 %d；未验证 %d；缺来源 %d；标记泄漏风险 %d。%s" % (
        n, n - n_unverified, n_unverified, n_missing_prov, n_leak,
        ("已阻断：存在 '已验证但无来源' 的声明，拒绝据此宣称。" if blocked else "来源完整性校验通过。"),
    ))

    blocks = [{"type": "text", "title": "总览", "text": summary}]

    # Main table
    cols = ["能力", "任务", "指标", "值", "基线", "已验证", "泄漏风险", "来源", "备注"]
    rows = []
    for x in items:
        rows.append([
            x["name"], x["task"], x["metric"],
            ("" if x["value"] is None else x["value"]),
            ("" if x["baseline"] is None else x["baseline"]),
            "是" if x["verified"] else "否",
            "⚠" if x["leakage"] else "",
            x["provenance"] or "（缺）",
            x["caveat"],
        ])
    blocks.append({"type": "table", "title": "能力清单（含来源）", "columns": cols, "rows": rows})

    # Bars only if all verified items share one metric with numeric values (avoid cross-metric misread)
    metrics = {x["metric"] for x in items if x["verified"] and isinstance(x["value"], (int, float)) and not x["leakage"]}
    bar_data = {}
    if len(metrics) == 1:
        for x in items:
            if x["verified"] and not x["leakage"] and isinstance(x["value"], (int, float)) and not isinstance(x["value"], bool):
                bar_data[x["name"]] = float(x["value"])
    if bar_data:
        blocks.append({"type": "bars", "title": "已验证能力（统一指标 %s）" % next(iter(metrics)),
                       "data": bar_data, "max": 1.0})

    if warnings:
        blocks.append({"type": "text", "title": "校验告警", "text": "；".join(warnings)})

    spec = {
        "title": manifest.get("title", "YUEJIAN capability card"),
        "subtitle": manifest.get("subtitle", ""),
        "blocks": blocks,
    }
    return {
        "spec": spec,
        "status": "blocked" if blocked else "ok",
        "n_items": n,
        "n_verified": n - n_unverified,
        "n_unverified": n_unverified,
        "n_missing_provenance": n_missing_prov,
        "n_leakage": n_leak,
        "warnings": warnings,
        "blocked": blocked,
    }


def render_card_html(manifest, require_provenance=True):
    res = build_card(manifest, require_provenance=require_provenance)
    res["html"] = render_report(res["spec"])
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build a self-contained capability card HTML from a manifest.")
    ap.add_argument("--manifest", required=True, help="manifest JSON {title, subtitle?, items:[...]}")
    ap.add_argument("--out", required=True, help="output .html path")
    ap.add_argument("--spec-out", help="optional path to also write the underlying report spec JSON")
    ap.add_argument("--allow-unverified", action="store_true",
                    help="do not block on 'verified but no provenance' (still warns)")
    args = ap.parse_args(argv)

    try:
        with open(args.manifest, "r", encoding="utf-8-sig") as f:
            manifest = json.load(f)
    except FileNotFoundError:
        print(json.dumps({"ok": False, "error": "manifest not found: %s" % args.manifest}, ensure_ascii=False))
        return 2
    except Exception as e:
        print(json.dumps({"ok": False, "error": "manifest parse error: %s" % e}, ensure_ascii=False))
        return 2

    res = build_card(manifest, require_provenance=not args.allow_unverified)
    write_report(res["spec"], args.out)
    if args.spec_out:
        with open(args.spec_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(res["spec"], ensure_ascii=False, indent=2) + "\n")

    out = {k: res[k] for k in ("status", "n_items", "n_verified", "n_unverified",
                               "n_missing_provenance", "n_leakage", "blocked", "warnings")}
    out["out"] = args.out
    print(json.dumps(out, ensure_ascii=False))
    return 1 if res["blocked"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
