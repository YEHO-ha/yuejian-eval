"""Multi-source task stress: the same reliability check across QA / summary / structured text.

  python tools/task_stress.py check  examples/stress_tasks/task_pairs.jsonl
  python tools/task_stress.py score  examples/stress_tasks/task_pairs.jsonl preds.jsonl
  python tools/task_stress.py run    examples/stress_tasks/task_pairs.jsonl --backend cfg.json --out preds.jsonl`n  python tools/task_stress.py compare examples/stress_tasks/task_pairs_600.jsonl a.jsonl b.jsonl --labels=g25,g27

`check` validates the pair set (ids, required fields, allowed labels, per-task coverage).
`score` reports **per-task accuracy with a fixed denominator**: every pair counts, predictions
that are missing or `failed` are reported separately and count as wrong — never silently dropped.
`run` drives any registered backend (mock / openai / command / local) over the pairs and writes
one prediction record per pair, including failures with their reason.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

LABELS = ("supports", "refutes", "insufficient")
REQUIRED = ("id", "task", "claim", "expected", "evidence")
TASKS_EXPECTED = ("qa", "summary", "table")


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def check(pairs, min_per_task=5, expected_tasks=TASKS_EXPECTED):
    problems = []
    seen = set()
    per_task = {}
    for p in pairs:
        pid = p.get("id")
        if not pid:
            problems.append("row without id")
            continue
        if pid in seen:
            problems.append("duplicate id: %s" % pid)
        seen.add(pid)
        for k in REQUIRED:
            if k not in p:
                problems.append("%s: missing field %r" % (pid, k))
        if p.get("expected") not in LABELS:
            problems.append("%s: bad expected %r" % (pid, p.get("expected")))
        ev = p.get("evidence")
        if not isinstance(ev, list) or not ev:
            problems.append("%s: evidence must be a non-empty list" % pid)
        elif any(not isinstance(e, dict) or "text" not in e for e in ev):
            problems.append("%s: evidence items need text" % pid)
        if not (p.get("claim") or "").strip():
            problems.append("%s: empty claim" % pid)
        per_task[p.get("task", "na")] = per_task.get(p.get("task", "na"), 0) + 1
    for t in expected_tasks:
        if per_task.get(t, 0) < min_per_task:
            problems.append("task %r has only %d pairs (min %d)" % (t, per_task.get(t, 0), min_per_task))
    return {"n_pairs": len(pairs), "per_task": per_task, "problems": problems, "ok": not problems}


def _ok(rec):
    return bool(rec) and rec.get("status", "completed") == "completed"


def export_probs(pairs, preds):
    """Convert a task-stress run into the probability dump the service pipeline consumes.

    Row out: {"id", "order", "probs", "gold"?, "shape"}. `order` is taken from the prediction when it
    is present (so a model's real label order survives), otherwise the canonical tristate order.
    Rows without a completed score vector are dropped and counted - never silently zero-filled.
    """
    out, dropped = [], 0
    for p in pairs:
        rec = preds.get(p["id"])
        scores = rec.get("scores") if isinstance(rec, dict) else None
        if isinstance(scores, str):
            try:
                scores = json.loads(scores)
            except Exception:
                scores = None
        if not (isinstance(scores, list) and len(scores) in (2, 3)
                and all(isinstance(x, (int, float)) for x in scores)):
            dropped += 1
            continue
        order = rec.get("order")
        if isinstance(order, str):
            try:
                order = json.loads(order.replace("'", '"'))
            except Exception:
                order = None
        if not (isinstance(order, list) and len(order) == len(scores)):
            order = LABELS[:len(scores)]
        row = {"id": p["id"], "order": list(order), "probs": [float(x) for x in scores]}
        if p.get("expected"):
            row["gold"] = p["expected"]
        if p.get("shape") or p.get("task"):
            row["shape"] = p.get("shape") or p.get("task")
        out.append(row)
    return out, dropped


def score(pairs, preds):
    """Per-task accuracy, fixed denominator, unknown/failed explicit, plus confusion by expected label."""
    out = {"n": len(pairs), "unknown": 0, "failed": 0, "correct": 0, "per_task": {}, "confusion": {}}
    for p in pairs:
        task = p.get("task", "na")
        st = out["per_task"].setdefault(task, {"n": 0, "correct": 0, "unknown": 0, "failed": 0})
        st["n"] += 1
        rec = preds.get(p["id"])
        if rec is None:
            out["unknown"] += 1
            st["unknown"] += 1
            pred = "missing"
        elif not _ok(rec):
            out["failed"] += 1
            st["failed"] += 1
            pred = "failed"
        else:
            pred = rec.get("relation", "missing")
        exp = p["expected"]
        out["confusion"].setdefault(exp, {})
        out["confusion"][exp][pred] = out["confusion"][exp].get(pred, 0) + 1
        if pred == exp:
            out["correct"] += 1
            st["correct"] += 1
    for task, st in out["per_task"].items():
        st["accuracy"] = round(st["correct"] / st["n"], 4) if st["n"] else None
    out["accuracy"] = round(out["correct"] / out["n"], 4) if out["n"] else None
    return out


def _predict(be, sample):
    """Call whichever entry point the adapter exposes.

    `local_backend.LocalClassificationBackend` takes a sample dict (`predict(sample)`), while
    `backends.LocalClassificationBackend` takes a pair (`predict(premise, hypothesis)`) plus a
    sample-shaped `verdict(sample)`. Calling `predict(sample)` on the latter raises
    `TypeError: predict() missing 1 required positional argument: 'hypothesis'` -- a real crash hit
    by `task_stress run` with a `kind: local_tristate` backend (fixed in 0.5.28).
    """
    verdict = getattr(be, "verdict", None)
    if callable(verdict):
        return verdict(sample)
    return be.predict(sample)


def run(pairs, backend, out_path):
    from backends import build_backend
    import importlib
    be = build_backend(backend)
    caps = be.capabilities() if hasattr(be, "capabilities") else {}
    rows = []
    for p in pairs:
        sample = {"id": p["id"], "question": p.get("question", ""), "answer": p["claim"],
                  "evidence": p["evidence"], "lang": p.get("lang"), "task": p.get("task")}
        rec = _predict(be, sample)
        rec = dict(rec)
        rec["id"] = p["id"]
        rows.append(rec)
    with open(out_path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return {"out": out_path, "n": len(rows),
            "completed": sum(1 for r in rows if r.get("status") == "completed"),
            "failed": sum(1 for r in rows if r.get("status") != "completed"),
            "capabilities": caps}


def main(argv=None):
    argv = argv or sys.argv
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd = argv[1]
    pairs = _load(argv[2])
    if cmd == "check":
        rep = check(pairs)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["ok"] else 1
    if cmd == "score":
        if len(argv) < 4:
            print("score needs a predictions jsonl")
            return 2
        preds = {r["id"]: r for r in _load(argv[3])}
        print(json.dumps(score(pairs, preds), ensure_ascii=False, indent=2))
        return 0
    if cmd == "compare":
        # compare PAIRS preds1.jsonl [preds2.jsonl ...] [--labels name1,name2...]
        # One row per model, plus the standard error so a delta can be judged against noise.
        files, names = [], []
        for a in argv[3:]:
            if a.startswith("--labels="):
                names = [n.strip() for n in a.split("=", 1)[1].split(",") if n.strip()]
            elif a.startswith("--labels"):
                continue
            else:
                files.append(a)
        if not files:
            print("compare needs at least one predictions jsonl")
            return 2
        names = names or [os.path.splitext(os.path.basename(f))[0] for f in files]
        rows = []
        for name, f in zip(names, files):
            rep = score(pairs, {r["id"]: r for r in _load(f)})
            n = rep["n"] or 1
            se = (rep["accuracy"] * (1 - rep["accuracy"]) / n) ** 0.5
            rows.append({"model": name, "accuracy": rep["accuracy"], "correct": rep["correct"], "n": rep["n"],
                         "se_pp": round(se * 100, 2),
                         "per_task": {k: v["accuracy"] for k, v in rep["per_task"].items()}})
        base = rows[0]
        for r in rows[1:]:
            r["delta_vs_" + base["model"] + "_pp"] = round((r["accuracy"] - base["accuracy"]) * 100, 2)
            r["sigma"] = round((r["accuracy"] - base["accuracy"]) / (base["se_pp"] / 100), 2) if base["se_pp"] else None
        print(json.dumps({"pairs": pairs[0].get("id", "")[:0] or len(pairs), "rows": rows}, ensure_ascii=False, indent=2))
        return 0
    if cmd == "export-probs":
        # export-probs PAIRS PREDS OUT.jsonl  -> the dump tools/service_pipeline.py consumes
        if len(argv) < 5:
            print("export-probs needs PAIRS PREDS OUT")
            return 2
        rows, dropped = export_probs(pairs, {r["id"]: r for r in _load(argv[3])})
        with open(argv[4], "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(json.dumps({"n": len(rows), "dropped": dropped, "out": argv[4]}))
        return 0 if rows else 1
    if cmd == "run":
        backend, out = None, None
        for i, a in enumerate(argv[3:]):
            if a == "--backend":
                backend = argv[4 + i]
            elif a.startswith("--backend="):
                backend = a.split("=", 1)[1]
            elif a == "--out":
                out = argv[4 + i]
            elif a.startswith("--out="):
                out = a.split("=", 1)[1]
        if not backend or not out:
            print("run needs --backend cfg.json --out preds.jsonl")
            return 2
        with open(backend, encoding="utf-8-sig") as fh:
            cfg = json.load(fh)
        print(json.dumps(run(pairs, cfg, out), ensure_ascii=False, indent=2))
        return 0
    print("unknown command", cmd)
    return 2


if __name__ == "__main__":
    sys.exit(main())
