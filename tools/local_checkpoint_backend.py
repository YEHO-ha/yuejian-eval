# -*- coding: utf-8 -*-
"""LocalCheckpointBackend — adapt a LOCAL HuggingFace sequence-classification checkpoint into the
workbench prediction JSONL contract ({id,status,relation,evidence_ids,spans}; relation in
supports/refutes/insufficient).

Two modes:
  --demo / --selftest   OFFLINE keyword heuristic (NO torch / transformers). Proves the I/O
                        contract and is what the test-suite / CI exercises on any machine.
  --ckpt PATH --rows IN --out OUT
                        REAL checkpoint inference (requires torch + transformers, ideally GPU).
                        Documented + validated on the server (see R_REAL_CKPT); NOT run in offline CI.

This is the *reusable adapter skeleton* distilled from the real-checkpoint E2E: swap the heuristic
for AutoModelForSequenceClassification and the rest of the contract is identical, so any local
checkpoint can feed the workbench's unified evaluation path.
"""
import argparse
import json
import os
import sys

POS = ["supports", "refutes", "insufficient"]


def classify_heuristic(claim, evidence):
    """Deterministic, dependency-free demo classifier (NOT a research metric)."""
    t = (str(claim) + " " + str(evidence)).lower()
    if any(w in t for w in ["无法", "不足以", "未提及", "没有提到", "insufficient", "no evidence", "does not say"]):
        return "insufficient"
    if any(w in t for w in ["反驳", "否认", "contradict", "incorrect", "不成立", "并非", "false", "wrong", "refutes"]):
        return "refutes"
    return "supports"


def make_pred(rid, relation):
    return {"id": rid, "status": "completed", "relation": relation,
            "evidence_ids": (["E1"] if relation != "insufficient" else []), "spans": []}


def _read_rows(path):
    """Read rows JSONL with friendly, non-traceback error reporting.

    Raises ValueError (caught by main -> clean stderr + non-zero exit) for a missing file or a
    malformed line, instead of surfacing a raw FileNotFoundError / JSONDecodeError traceback.
    """
    if not path:
        raise ValueError("no --rows path given")
    if not os.path.exists(path):
        raise ValueError("rows file not found: %s" % path)
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError("invalid JSON on line %d of %s: %s" % (lineno, path, e))
    return rows


def _validate_ckpt(ckpt):
    """Return None if the path looks like a HuggingFace checkpoint dir, else a friendly message."""
    if not ckpt:
        return "no --ckpt path given"
    if not os.path.exists(ckpt):
        return "checkpoint path not found: %s" % ckpt
    if not os.path.isdir(ckpt):
        return "checkpoint path is not a directory: %s" % ckpt
    if not os.path.exists(os.path.join(ckpt, "config.json")):
        return "checkpoint dir has no config.json (not a HuggingFace checkpoint dir): %s" % ckpt
    return None


def run_demo(rows, out):
    preds = []
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            rel = classify_heuristic(r.get("claim") or r.get("question", ""), r.get("evidence", ""))
            p = make_pred(r.get("id"), rel)
            preds.append(p)
            fh.write(json.dumps(p, ensure_ascii=False) + "\n")
    return preds


def run_real(ckpt, rows, out, max_len=384, batch=32):
    ckpt_err = _validate_ckpt(ckpt)
    if ckpt_err:
        sys.stderr.write("ERROR: %s\n" % ckpt_err)
        return 2
    try:
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("ERROR: real checkpoint mode needs torch+transformers (%s). "
                         "Use --demo for the offline contract check.\n" % e)
        return 3
    try:
        tok = AutoTokenizer.from_pretrained(ckpt)
        model = AutoModelForSequenceClassification.from_pretrained(ckpt, torch_dtype=torch.float16).cuda().eval()
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("ERROR: failed to load checkpoint %s: %s\n" % (ckpt, e))
        return 3
    if not rows:
        sys.stderr.write("WARNING: 0 input rows; writing empty predictions to %s\n" % out)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            pass
        return 0
    prem = [str(r.get("evidence", "")) for r in rows]
    hyp = [str(r.get("claim") or r.get("question", "")) for r in rows]
    rels = []
    for i in range(0, len(rows), batch):
        enc = tok(prem[i:i + batch], hyp[i:i + batch], truncation=True, max_length=max_len,
                  padding=True, return_tensors="pt").to("cuda")
        with torch.no_grad():
            lg = model(**enc).logits.float()
        pr = torch.softmax(lg, -1).cpu().tolist()
        for p in pr:
            rels.append(POS[max(range(3), key=lambda k: p[k])])
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        for r, rel in zip(rows, rels):
            fh.write(json.dumps(make_pred(r.get("id"), rel), ensure_ascii=False) + "\n")
    return 0


SELFTEST_ROWS = [
    {"id": "s1", "claim": "该说法成立", "evidence": "多项证据支持该说法", "gold": "supports"},
    {"id": "s2", "claim": "该说法成立", "evidence": "权威来源反驳了它，认为不成立", "gold": "refutes"},
    {"id": "s3", "claim": "该说法成立", "evidence": "资料中并未提及此事，无法判断", "gold": "insufficient"},
]


def selftest():
    expect = {"s1": "supports", "s2": "refutes", "s3": "insufficient"}
    ok = True
    for r in SELFTEST_ROWS:
        rel = classify_heuristic(r["claim"], r["evidence"])
        good = (rel == expect[r["id"]])
        ok = ok and good
        print("%s %s -> %s (expect %s)" % ("OK" if good else "BAD", r["id"], rel, expect[r["id"]]))
    # contract shape check
    p = make_pred("x", "insufficient")
    shape_ok = (p["status"] == "completed" and p["relation"] == "insufficient" and p["evidence_ids"] == [] and p["spans"] == [])
    q = make_pred("y", "supports")
    shape_ok = shape_ok and (q["evidence_ids"] == ["E1"])
    print("contract_shape", "OK" if shape_ok else "BAD")
    allok = ok and shape_ok
    print("SELFTEST", "PASS" if allok else "FAIL")
    return 0 if allok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Adapt a local HF checkpoint (or demo heuristic) to workbench preds.")
    ap.add_argument("--demo", action="store_true", help="offline heuristic mode (needs --rows --out)")
    ap.add_argument("--selftest", action="store_true", help="run built-in offline contract self-test")
    ap.add_argument("--ckpt", help="path to local HF checkpoint (real mode)")
    ap.add_argument("--rows", help="input rows JSONL (id, claim/question, evidence[, gold])")
    ap.add_argument("--out", help="output preds JSONL")
    ap.add_argument("--max-len", type=int, default=384)
    ap.add_argument("--batch", type=int, default=32)
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.demo:
        if not (a.rows and a.out):
            ap.error("--demo needs --rows and --out")
        try:
            rows = _read_rows(a.rows)
        except ValueError as e:
            sys.stderr.write("ERROR: %s\n" % e)
            return 2
        preds = run_demo(rows, a.out)
        print(json.dumps({"mode": "demo", "n": len(preds), "out": a.out}, ensure_ascii=False))
        return 0
    if a.ckpt:
        if not (a.rows and a.out):
            ap.error("--ckpt needs --rows and --out")
        try:
            rows = _read_rows(a.rows)
        except ValueError as e:
            sys.stderr.write("ERROR: %s\n" % e)
            return 2
        rc = run_real(a.ckpt, rows, a.out, a.max_len, a.batch)
        if rc == 0:
            print(json.dumps({"mode": "real", "ckpt": a.ckpt, "n": len(rows), "out": a.out}, ensure_ascii=False))
        return rc
    ap.error("choose --selftest, --demo, or --ckpt")


if __name__ == "__main__":
    sys.exit(main())
