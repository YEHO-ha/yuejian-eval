# -*- coding: utf-8 -*-
"""Execute a real side-by-side comparison of configured relation models.

Each model is run through the frozen `yuejian_eval.py` on the same dataset; the
resulting prediction probability dumps are scored with the existing
`tools/compare_models.py` logic.  The runner never trains, never downloads, and
only writes under the executor's run directory.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from tools.compare_models import score  # noqa: E402


def _load_rows(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _gold(row):
    if "gold" in row and row["gold"] is not None:
        return row["gold"]
    ref = row.get("reference") or {}
    if isinstance(ref, dict):
        return ref.get("relation")
    return None


def _run_one(name, model_path, dataset, labels, max_length, device, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    report = os.path.join(out_dir, "report.json")
    preds = os.path.join(out_dir, "predictions.jsonl")
    argv = [sys.executable, os.path.join(HERE, "yuejian_eval.py"), dataset,
            "--local-model", model_path,
            "--label-order", ",".join(labels),
            "--device", device, "--max-length", str(max_length),
            "--report", report, "--save-predictions", preds]
    env = dict(os.environ)
    env["PYTHONPATH"] = HERE + os.pathsep + env.get("PYTHONPATH", "")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    proc = subprocess.run(argv, cwd=HERE, env=env, capture_output=True, text=True)
    with open(os.path.join(out_dir, "stdout.log"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(proc.stdout or "")
    with open(os.path.join(out_dir, "stderr.log"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(proc.stderr or "")
    if proc.returncode != 0:
        return {"name": name, "status": "failed", "exit_code": proc.returncode,
                "error": (proc.stderr or "")[-500:], "report": report, "predictions": preds}
    gold = {str(r.get("id")): _gold(r) for r in _load_rows(dataset)}
    rows = []
    with open(preds, encoding="utf-8-sig") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            scores = r.get("scores")
            if not isinstance(scores, list) or len(scores) != len(labels):
                continue
            rows.append({"id": r.get("id"), "order": list(labels), "probs": scores,
                         "gold": gold.get(str(r.get("id")))})
    result = score(rows)
    result.update({"name": name, "status": "completed", "report": report,
                   "predictions": preds, "n_rows": len(rows)})
    return result


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--model", action="append", required=True, help="name=path")
    ap.add_argument("--labels", default="supports,refutes,insufficient")
    ap.add_argument("--max-length", type=int, default=384)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    labels = [x.strip() for x in a.labels.split(",") if x.strip()]
    root = os.path.dirname(os.path.abspath(a.out))
    models = []
    for item in a.model:
        if "=" not in item:
            ap.error("--model must be name=path")
        name, path = item.split("=", 1)
        models.append((name, path))
    results = []
    for i, (name, path) in enumerate(models):
        results.append(_run_one(name, path, a.dataset, labels, a.max_length, a.device,
                                os.path.join(root, "compare_%d_%s" % (i + 1, name))))
    payload = {"task": "compare", "dataset": a.dataset, "labels": labels,
               "models": [r.get("name") for r in results], "results": results,
               "status": "completed" if all(r.get("status") == "completed" for r in results) else "failed"}
    os.makedirs(root, exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
