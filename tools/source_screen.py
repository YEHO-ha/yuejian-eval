"""source_screen: turn heterogeneous RAW dataset files into a canonical, annotation-ready
candidate pool -- one step upstream of `pilot_pack` and `annotate_kit`.

Why: building an annotation set starts from messy source files (different field names, nested
payloads, per-record licence / quality flags, groups that must not span splits). Doing that by hand
per source is repetitive and error-prone, and it is where provenance (which source, which licence,
which group) silently gets dropped. This tool makes the screening mechanical and preserves provenance:

  read one or more --src JSONL files
  map arbitrary field paths (dotted, e.g. payload.text) to the canonical fields:
      id, claim, evidence, label(optional source polarity), license, group
  filter (min claim length; drop rows whose quality-flag field is a non-empty list; require licence)
  emit canonical candidate rows with relation/unknown/char_span left NULL (this is NOT gold)
  print / --report a compliance summary (per source, per group, licence distribution, drop reasons)

The output is directly consumable by `pilot_pack make` (it reads id/claim/evidence and builds the blind
packet + sealed key) and by `annotate_kit`. Kept torch-free and dependency-free on purpose.

Usage:
  python -m yuejian_tools.source_screen --src hk.jsonl \
      --map id=record_id,claim=payload.text,group=task,license=license_recorded \
      --source-name hkcancor --drop-if-flags quality_flags --min-len 10 --require-license \
      --out cand.jsonl --report cand_report.json
  python -m yuejian_tools.source_screen --src nli.jsonl \
      --map id=id,claim=hypothesis,evidence=premise,label=label --source-name canto_nlu_nli \
      --out nli_cand.jsonl

Exit codes: 0 ok; 2 unusable input (no files / all rows dropped / bad --map).
"""
import argparse
import json
import statistics
import sys

CANON = ("id", "source_id", "license", "group_id", "claim", "evidence",
         "source_label", "relation", "unknown", "char_span", "evidence_count")


def _get(obj, path):
    """Dotted-path getter. Returns None if any hop is missing. Also handles a leading '@' literal."""
    if path is None:
        return None
    if path.startswith("@"):
        return path[1:]
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def _join_ev(v):
    """evidence may be a str, or a list of str / {'text':...} dicts -> join with newlines."""
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        out = []
        for e in v:
            if isinstance(e, dict):
                out.append(str(e.get("text", "")))
            else:
                out.append(str(e))
        return "\n".join(out)
    return str(v)


def parse_map(s):
    mapping = {}
    if not s:
        return mapping
    for chunk in s.split(","):
        if not chunk.strip():
            continue
        if "=" not in chunk:
            raise ValueError("bad --map chunk (need key=path): %r" % chunk)
        k, v = chunk.split("=", 1)
        mapping[k.strip()] = v.strip()
    return mapping


def build(records, mapping, source_name="", license_default="", min_len=0,
          drop_flags_field=None, require_license=False, dedup_claim=False):
    """Transform raw records -> (candidates, report). Pure function; used by tests + main."""
    out = []
    drop = {"empty_claim": 0, "short_claim": 0, "flagged": 0, "no_license": 0, "dup_claim": 0}
    seen = set()
    for i, r in enumerate(records, start=1):
        claim = _get(r, mapping.get("claim"))
        claim = "" if claim is None else str(claim)
        if not claim.strip():
            drop["empty_claim"] += 1
            continue
        if len(claim) < min_len:
            drop["short_claim"] += 1
            continue
        if drop_flags_field:
            flags = _get(r, drop_flags_field)
            if isinstance(flags, list) and len(flags) > 0:
                drop["flagged"] += 1
                continue
        lic = _get(r, mapping.get("license")) if mapping.get("license") else None
        lic = lic if lic else (license_default or "")
        if require_license and not lic:
            drop["no_license"] += 1
            continue
        if dedup_claim:
            key = claim.strip()
            if key in seen:
                drop["dup_claim"] += 1
                continue
            seen.add(key)
        evid = _join_ev(_get(r, mapping.get("evidence"))) if mapping.get("evidence") else ""
        _id = _get(r, mapping.get("id")) if mapping.get("id") else None
        _id = str(_id) if _id is not None else "%s:%d" % (source_name or "src", i)
        grp = _get(r, mapping.get("group")) if mapping.get("group") else None
        grp = str(grp) if grp is not None else (source_name or "src")
        lab = _get(r, mapping.get("label")) if mapping.get("label") else None
        rec = {
            "id": _id,
            "source_id": source_name or "src",
            "license": lic,
            "group_id": (source_name or "src") + "/" + grp,
            "claim": claim,
            "evidence": evid,
            "source_label": lab,
            "relation": None,
            "unknown": None,
            "char_span": None,
            "evidence_count": 1 if evid else 0,
            "provenance": {"row": i},
        }
        out.append(rec)
    # report
    by_source, by_group, lic_dist = {}, {}, {}
    lens = []
    for rec in out:
        by_source[rec["source_id"]] = by_source.get(rec["source_id"], 0) + 1
        by_group[rec["group_id"]] = by_group.get(rec["group_id"], 0) + 1
        lic_dist[rec["license"] or "<none>"] = lic_dist.get(rec["license"] or "<none>", 0) + 1
        lens.append(len(rec["claim"]))
    report = {
        "n_in": len(records), "n_out": len(out),
        "dropped": {k: v for k, v in drop.items() if v},
        "by_source": by_source, "n_groups": len(by_group),
        "licenses": lic_dist,
        "claim_len": ({"min": min(lens), "median": statistics.median(lens), "max": max(lens)} if lens else {}),
    }
    return out, report


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Screen raw dataset files into a canonical annotation candidate pool.")
    ap.add_argument("--src", action="append", default=[], help="raw JSONL file (repeatable)")
    ap.add_argument("--map", default="", help="comma list key=path (id,claim,evidence,label,license,group); dotted paths ok")
    ap.add_argument("--source-name", default="", help="source_id stamped on all rows of the (first) src")
    ap.add_argument("--license-default", default="", help="licence to use when a row has no licence field")
    ap.add_argument("--min-len", type=int, default=0, help="drop claims shorter than N chars")
    ap.add_argument("--drop-if-flags", default=None, help="field whose non-empty list flags a row for dropping")
    ap.add_argument("--require-license", action="store_true", help="drop rows without a licence")
    ap.add_argument("--dedup-claim", action="store_true", help="drop duplicate claim texts")
    ap.add_argument("--out", required=True, help="candidate JSONL output")
    ap.add_argument("--report", default=None, help="optional JSON compliance report output")
    args = ap.parse_args(argv)
    if not args.src:
        print("error: need at least one --src", file=sys.stderr)
        return 2
    try:
        mapping = parse_map(args.map)
    except ValueError as e:
        print("error:", e, file=sys.stderr)
        return 2
    if "claim" not in mapping:
        print("error: --map must include claim=<path>", file=sys.stderr)
        return 2
    all_recs, agg = [], {"n_in": 0, "n_out": 0, "dropped": {}, "by_source": {}, "n_groups": 0, "licenses": {}, "claim_len": {}}
    for idx, src in enumerate(args.src):
        try:
            rows = _load(src)
        except Exception as e:  # noqa: BLE001
            print("error: cannot read %s: %s" % (src, e), file=sys.stderr)
            return 2
        name = args.source_name if idx == 0 and args.source_name else (args.source_name or "src%d" % (idx + 1))
        cand, rep = build(rows, mapping, source_name=name, license_default=args.license_default,
                          min_len=args.min_len, drop_flags_field=args.drop_if_flags,
                          require_license=args.require_license, dedup_claim=args.dedup_claim)
        for r in cand:
            r["provenance"]["file"] = src
        all_recs.extend(cand)
        agg["n_in"] += rep["n_in"]
        agg["n_out"] += rep["n_out"]
        for k, v in rep["dropped"].items():
            agg["dropped"][k] = agg["dropped"].get(k, 0) + v
        for k, v in rep["by_source"].items():
            agg["by_source"][k] = agg["by_source"].get(k, 0) + v
        for k, v in rep["licenses"].items():
            agg["licenses"][k] = agg["licenses"].get(k, 0) + v
        agg["n_groups"] += rep["n_groups"]
        if rep.get("claim_len"):
            agg["claim_len"] = rep["claim_len"]
    if not all_recs:
        print("error: all rows dropped", file=sys.stderr)
        return 2
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        for r in all_recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps({"candidates": len(all_recs), "report": agg}, ensure_ascii=False))
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(agg, fh, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
