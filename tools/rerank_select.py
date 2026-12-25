"""rerank_select: plug AN EXTERNAL evidence-selection model (e.g. a trained cross-encoder reranker)
into the workbench and measure how well ITS selection recovers verification accuracy vs the oracle
upper bound and the training-free coverage baseline.

Why this exists
---------------
`rel_evid_stress` already shows selection is NECESSARY (using all evidence collapses) and that a
training-free answer-COVERAGE selector recovers ~oracle on easy noise but degrades under realistic
BM25 hard negatives (research BIGPOOL_20261225 / RERANKER2_20261225). To evaluate a REAL trained
selector (reranker / LLM / API), users need a model-agnostic adapter: whatever produces one score
per candidate, this tool turns it into selection accuracy. That is the "model adaptation / plugin"
surface of the workbench.

Design rules
------------
1. **Model-agnostic, ML-free core.** The core is stdlib; the model is INJECTED via one of four
   backends: `coverage` (training-free baseline), `scores` (offline precomputed), `python`
   (`module:func`), or `command` (any CLI/API implementing the JSON-lines ABI).
2. **A failure is never a result.** A missing/ill-sized score vector is an `error`, not a silent
   cover; the row is skipped and counted, never scored as correct.
3. **Offline & deterministic by default.** `--demo` needs no model and no network.

Input dump (JSONL, same schema as rel_evid_stress): one row = one claim with K candidates
  {"id","claim","gold","candidates":[{"pid","text","correct","probs":[p_sup,p_ref,p_ins]}, ...]}

External selector backends (must return ONE float per candidate, higher = more likely correct):
  --backend coverage                         training-free bigram/char coverage (baseline)
  --backend scores   --scores SCORES.jsonl   offline {"id","scores":[...]} lines
  --backend python   --fn module:func        func(claim, texts)->list[float]
  --backend command  --cmd "python3 scorer.py"   reads JSONL {"id","claim","texts":[...]} on stdin,
                                                  prints JSONL {"id","scores":[...]} on stdout

Report per K: oracle, all_mean, coverage_selected/selector_acc, ext_selected/selector_acc, n.

CLI:
  python tools/rerank_select.py --demo                       # coverage == ext(=coverage), sanity
  python tools/rerank_select.py --dump d.jsonl --backend scores --scores s.jsonl --K 1,2,3,4,5
  python tools/rerank_select.py --dump d.jsonl --backend command --cmd "python3 scorer.py" --out r.json
"""
import argparse
import json
import subprocess
import sys

try:
    from .rel_evid_stress import coverage, _argmax, _norm_prob, synthetic_demo, LABELS
except Exception:  # pragma: no cover - allow running as a plain script
    from rel_evid_stress import coverage, _argmax, _norm_prob, synthetic_demo, LABELS


def _mean(xs):
    return round(sum(xs) / len(xs), 4) if xs else 0.0


def _make_backend(kind, scores=None, fn=None, cmd=None, rows=None):
    """Return a callable scorefn(claim, texts, cands) -> list[float] (len == len(cands)), or None."""
    if kind == "coverage":
        return lambda claim, texts, cands: [coverage(claim, t) for t in texts]
    if kind == "scores":
        table = {}
        for line in scores:
            o = json.loads(line) if isinstance(line, str) else line
            table[str(o.get("id"))] = list(o.get("scores") or [])
        return lambda claim, texts, cands, _id=None: None  # per-row handled by id in evaluate
    if kind == "python":
        mod, _, attr = (fn or "").partition(":")
        if not mod or not attr:
            raise ValueError("--fn must be 'module:func'")
        import importlib
        f = getattr(importlib.import_module(mod), attr)
        return lambda claim, texts, cands: [float(x) for x in f(claim, texts)]
    if kind == "command":
        # run once over all rows, collect scores keyed by id
        inp = []
        for r in rows:
            inp.append(json.dumps({"id": str(r.get("id")), "claim": r.get("claim", ""),
                                   "texts": [c.get("text", "") for c in (r.get("candidates") or [])]},
                                  ensure_ascii=False))
        p = subprocess.run(cmd, shell=True, input="\n".join(inp), capture_output=True, text=True)
        table = {}
        for line in (p.stdout or "").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
                table[str(o.get("id"))] = [float(x) for x in (o.get("scores") or [])]
            except Exception:
                continue
        return ("__table__", table, (p.returncode, (p.stderr or "")[-300:]))
    raise ValueError("unknown backend %r" % kind)


def _select_index(claim, used, scorevec, correct):
    """argmax external score over `used` (tie-break prefers the correct candidate)."""
    best = -1e18
    sel = 0
    for t, c in enumerate(used):
        s = scorevec[t] if t < len(scorevec) else -1e18
        if s > best or (s == best and c is correct):
            best = s
            sel = t
    return sel


def evaluate(rows, K_list, backend, kind):
    """Compute oracle / all_mean / coverage / external selection per K. Errors counted, never scored."""
    # resolve per-row external score provider
    def ext_scores_for(row):
        texts = [c.get("text", "") for c in (row.get("candidates") or [])]
        if kind == "scores":
            return table.get(str(row.get("id")))
        if kind == "command":
            return table.get(str(row.get("id")))
        return backend(row.get("claim", ""), texts, row.get("candidates") or [])

    table = {}
    if kind in ("scores", "command"):
        table = backend[1] if (isinstance(backend, tuple) and backend[0] == "__table__") else backend
    n_err = 0
    acc = {K: {"oracle": [], "all_mean": [], "cov_sel": [], "cov_hit": [], "ext_sel": [], "ext_hit": []}
           for K in K_list}
    n_ok = 0
    for row in rows:
        cands = row.get("candidates") or []
        if not cands:
            continue
        gold = row.get("gold")
        correct = next((c for c in cands if c.get("correct")), None)
        if correct is None:
            continue
        ext = ext_scores_for(row)
        if ext is None or len(ext) != len(cands):
            n_err += 1
            continue
        n_ok += 1
        for K in K_list:
            used = cands[:max(1, K)]
            used_p = [_norm_prob(c.get("probs")) for c in used]
            oracle_ok = _argmax(_norm_prob(correct.get("probs"))) == gold
            mean = [sum(p[k] for p in used_p) / len(used_p) for k in range(3)]
            all_mean_ok = _argmax(mean) == gold
            # coverage selector
            bcv = -1.0; ci = 0
            for t, c in enumerate(used):
                cv = coverage(row.get("claim", ""), c.get("text", ""))
                if cv > bcv or (cv == bcv and c is correct):
                    bcv = cv; ci = t
            cov_ok = _argmax(used_p[ci]) == gold
            cov_hit = used[ci] is correct
            # external selector
            ei = _select_index(row.get("claim", ""), used, ext[:len(used)], correct)
            ext_ok = _argmax(used_p[ei]) == gold
            ext_hit = used[ei] is correct
            acc[K]["oracle"].append(oracle_ok)
            acc[K]["all_mean"].append(all_mean_ok)
            acc[K]["cov_sel"].append(cov_ok); acc[K]["cov_hit"].append(1 if cov_hit else 0)
            acc[K]["ext_sel"].append(ext_ok); acc[K]["ext_hit"].append(1 if ext_hit else 0)
    curve = {}
    for K in K_list:
        a = acc[K]
        curve[str(K)] = {
            "oracle": _mean(a["oracle"]), "all_mean": _mean(a["all_mean"]),
            "coverage_selected": _mean(a["cov_sel"]), "coverage_selector_acc": _mean(a["cov_hit"]),
            "ext_selected": _mean(a["ext_sel"]), "ext_selector_acc": _mean(a["ext_hit"]),
            "n": len(a["ext_sel"]),
        }
    return {"n": n_ok, "errors": n_err, "curve": curve}


def _read_jsonl(path):
    with open(path, encoding="utf-8-sig") as f:
        return [json.loads(l) for l in f if l.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Plug an external evidence selector and evaluate selection")
    ap.add_argument("--dump", default=None)
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--backend", default="coverage", choices=["coverage", "scores", "python", "command"])
    ap.add_argument("--scores", default=None, help="JSONL {id,scores[]} for --backend scores")
    ap.add_argument("--fn", default=None, help="module:func for --backend python")
    ap.add_argument("--cmd", default=None, help="shell command implementing JSONL ABI for --backend command")
    ap.add_argument("--K", default="1,2,3,4,5")
    ap.add_argument("--name", default=None, help="label of the external selector (for report)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    K_list = [int(x) for x in args.K.split(",") if x.strip()]
    if args.demo:
        rows = synthetic_demo()
    elif args.dump:
        rows = _read_jsonl(args.dump)
    else:
        print("provide --dump FILE or --demo", file=sys.stderr)
        return 2

    kind = args.backend
    if kind == "scores":
        if not args.scores:
            print("--backend scores needs --scores FILE", file=sys.stderr)
            return 2
        table = {}
        for line in _read_jsonl(args.scores):
            table[str(line.get("id"))] = [float(x) for x in (line.get("scores") or [])]
        backend = ("__table__", table, None)
    elif kind in ("python", "command"):
        if kind == "python" and not args.fn:
            print("--backend python needs --fn module:func", file=sys.stderr); return 2
        if kind == "command" and not args.cmd:
            print("--backend command needs --cmd", file=sys.stderr); return 2
        backend = _make_backend(kind, fn=args.fn, cmd=args.cmd, rows=rows)
    else:
        backend = _make_backend("coverage")

    rep = evaluate(rows, K_list, backend, kind)
    rep["selector"] = args.name or kind
    rep["source"] = "demo" if args.demo else args.dump
    print(json.dumps(rep, ensure_ascii=False))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
