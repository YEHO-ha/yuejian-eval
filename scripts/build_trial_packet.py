# -*- coding: utf-8 -*-
"""Build the P11 human-trial packet from real P10 ANLI artifacts.

The packet contains only real dataset rows and real model predictions already
recorded in P10.  It does NOT contain human responses; the packet status stays
BLOCKED until a real participant fills the review fields.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

MAP = {"contradiction": "refutes", "entailment": "supports", "neutral": "insufficient"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="examples/p10_nlp/anli.jsonl")
    ap.add_argument("--predictions", default="docs/P10_AGENT_0.7.0_20261230/p10_nlp/anli/predictions.jsonl")
    ap.add_argument("--out", default="examples/p11_trial/trial_packet.json")
    ap.add_argument("--n", type=int, default=3)
    args = ap.parse_args(argv)
    rows = {}
    for line in Path(args.data).read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            row = json.loads(line)
            rows[row["id"]] = row
    preds = []
    for line in Path(args.predictions).read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            preds.append(json.loads(line))
    from collections import Counter
    majority = Counter(MAP.get(p["gold"]) for p in preds if p.get("gold") in MAP).most_common(1)
    majority = majority[0][0] if majority else "insufficient"
    cases = []
    for pred in preds:
        if len(cases) >= args.n:
            break
        row = rows.get(pred["id"])
        if not row or pred.get("gold") not in MAP or pred.get("prediction") not in MAP:
            continue
        expected = MAP[pred["gold"]]
        cases.append({
            "case_id": pred["id"],
            "claim": row.get("hypothesis", ""),
            "evidence": row.get("premise", ""),
            "expected_relation": expected,
            "model_a": {"name": "P10 mDeBERTa ANLI local inference",
                        "prediction": MAP[pred["prediction"]]},
            "model_b": {"name": "majority-class baseline (computed from the same prediction file)",
                        "prediction": majority},
            "review_fields": {"human_relation": ""},
            "provenance": {"dataset": "ANLI subset shipped as examples/p10_nlp/anli.jsonl",
                           "prediction_artifact": args.predictions,
                           "prediction_status": "actual P10 local inference, already recorded; not rerun here"},
        })
    payload = {
        "schema": "yuejian.p11_trial_packet.v1",
        "status": "BLOCKED_NO_REAL_PARTICIPANT",
        "note": "Do not fill review_fields by AI. Only a real participant may complete this packet.",
        "source": "ANLI real rows + P10 model predictions",
        "license_note": "ANLI example data is used internally; verify upstream license before redistribution.",
        "cases": cases,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(out), "n_cases": len(cases), "status": payload["status"]},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
