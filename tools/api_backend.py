"""api_backend: plug any OpenAI-compatible chat model into the workbench.

Why this exists
---------------
Every tool in this package so far consumes *stored* scores or a local checkpoint. A real user has neither: they have an
API key and a model name. This module turns that into the same normalised rows (`{"id", "label", "spans"?, "raw"}`) the
rest of the workbench already understands, so `span_eval` / relation metrics / the HTML report work unchanged.

Design rules
------------
1. **A failure is never a result.** Every row ends up `ok` or `error` with the stage that failed; unparsable model output
   is an `error`, not a silent "insufficient". (Counting a broken call as a prediction is how benchmarks get inflated.)
2. **Dry run is free and always available.** `--dry-run` renders the exact request and touches no network.
3. **No secrets in config.** Only the *name* of the environment variable holding the key.

Config (JSON)
-------------
{
  "base_url": "https://api.example.com/v1/chat/completions",
  "model": "some-model",
  "api_key_env": "MY_API_KEY",
  "temperature": 0.0,
  "max_tokens": 256,
  "labels": ["supports", "refutes", "insufficient"],
  "prompt_file": "prompt.txt",           # optional; uses {question} and {evidence}
  "prompt": "...{question}...{evidence}..."   # or inline
}

CLI
---
    python tools/api_backend.py --config cfg.json --rows rows.jsonl --out preds.jsonl [--dry-run] [--limit N]
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_PROMPT = (
    "You are a fact-checking assistant. Decide whether the EVIDENCE supports, refutes, or is insufficient for the CLAIM.\n"
    "Answer with exactly one word: supports, refutes, or insufficient.\n\n"
    "CLAIM: {question}\nEVIDENCE: {evidence}\nANSWER:"
)


def load_config(path):
    with open(path, encoding="utf-8-sig") as fh:
        cfg = json.load(fh)
    if "base_url" not in cfg or "model" not in cfg:
        raise ValueError("config needs at least base_url and model")
    cfg.setdefault("temperature", 0.0)
    cfg.setdefault("max_tokens", 256)
    cfg.setdefault("labels", ["supports", "refutes", "insufficient"])
    cfg.setdefault("timeout", 60)
    cfg.setdefault("retries", 2)
    if "prompt_file" in cfg and not cfg.get("prompt"):
        with open(os.path.join(os.path.dirname(os.path.abspath(path)), cfg["prompt_file"]), encoding="utf-8-sig") as fh:
            cfg["prompt"] = fh.read()
    cfg.setdefault("prompt", DEFAULT_PROMPT)
    return cfg


def evidence_text(row):
    ev = row.get("evidence")
    if ev is None and row.get("context") is not None:
        ev = row.get("context")
    if isinstance(ev, (list, tuple)):
        ev = "\n".join(str(x) for x in ev)
    return "" if ev is None else str(ev)


def build_request(row, cfg):
    """Render the exact HTTP request for one row. Pure function - no network, so --dry-run and tests share it."""
    content = (cfg.get("prompt") or DEFAULT_PROMPT).replace("{question}", str(row.get("question") or row.get("claim") or "")) \
                           .replace("{evidence}", evidence_text(row))
    payload = {"model": cfg["model"],
               "messages": [{"role": "user", "content": content}],
               "temperature": cfg["temperature"],
               "max_tokens": cfg["max_tokens"]}
    headers = {"Content-Type": "application/json"}
    key_env = cfg.get("api_key_env")
    if key_env:
        key = os.environ.get(key_env)
        if key:
            headers["Authorization"] = "Bearer " + key
    return {"url": cfg["base_url"], "payload": payload, "headers": headers, "content": content}


def parse_label(text, cfg):
    """Pick a label out of free-form model output. Longest label first so 'insufficient' never matches 'sufficient'."""
    low = (text or "").strip().lower()
    for lab in sorted(cfg["labels"], key=len, reverse=True):
        if lab.lower() in low:
            return lab
    return None


def call(request, cfg, _opener=None):
    data = json.dumps(request["payload"]).encode("utf-8")
    req = urllib.request.Request(request["url"], data=data, headers=request["headers"], method="POST")
    opener = _opener or urllib.request.urlopen
    with opener(req, timeout=cfg["timeout"]) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_text(resp):
    """OpenAI-compatible shape, with a couple of fallbacks. Anything else is an error the caller must see."""
    if isinstance(resp, dict):
        choices = resp.get("choices")
        if choices:
            msg = choices[0].get("message") or {}
            if isinstance(msg.get("content"), str):
                return msg["content"]
            if isinstance(choices[0].get("text"), str):
                return choices[0]["text"]
        if isinstance(resp.get("output_text"), str):
            return resp["output_text"]
    raise ValueError("no text in response")


def _remote_authorized(flag=None):
    """Fail-closed egress gate: real network is allowed only when explicitly authorized.

    Project-wide rule: "G_REMOTE unauthorized => zero external calls". A dry run (or a caller-injected
    opener, i.e. tests/mocks) never touches the network, so it is always allowed.
    """
    if flag is not None:
        return bool(flag)
    return os.environ.get("G_REMOTE", "").strip().lower() in ("1", "true", "yes", "on", "authorized")


def predict(rows, cfg, dry_run=False, _opener=None, sleep=time.sleep, authorized=None):
    real_network = (not dry_run) and (_opener is None)
    if real_network and not _remote_authorized(authorized):
        raise PermissionError(
            "G_REMOTE not authorized: refusing to make external API calls. "
            "Set G_REMOTE=1 to authorize real egress, or use --dry-run to only render requests.")
    out = []
    for row in rows:
        req = build_request(row, cfg)
        rec = {"id": row.get("id"), "label": None, "spans": None, "raw": None, "ok": False, "error": None}
        if dry_run:
            rec["raw"] = req["content"]
            rec["ok"] = True
            rec["dry_run"] = True
            out.append(rec)
            continue
        attempt = 0
        while True:
            try:
                resp = call(req, cfg, _opener=_opener)
                text = extract_text(resp)
                lab = parse_label(text, cfg)
                rec["raw"] = text
                if lab is None:
                    rec["error"] = "unparsable_label"
                else:
                    rec["label"] = lab
                    rec["ok"] = True
                break
            except urllib.error.HTTPError as e:
                body = ""
                try:
                    body = e.read().decode("utf-8", "replace")[:200]
                except Exception:
                    pass
                if e.code in (429, 500, 502, 503, 504) and attempt < cfg["retries"]:
                    attempt += 1
                    sleep(min(2 ** attempt, 8))
                    continue
                rec["error"] = "http_%d %s" % (e.code, body)
                break
            except Exception as e:  # noqa: BLE001 - every transport problem must surface per row
                if attempt < cfg["retries"]:
                    attempt += 1
                    sleep(min(2 ** attempt, 8))
                    continue
                rec["error"] = "%s: %s" % (type(e).__name__, e)
                break
        out.append(rec)
    return out


def summarize(results):
    n = len(results)
    ok = sum(1 for r in results if r["ok"])
    errs = {}
    for r in results:
        if not r["ok"]:
            errs[r["error"] or "unknown"] = errs.get(r["error"] or "unknown", 0) + 1
    labels = {}
    for r in results:
        if r["ok"] and r.get("label"):
            labels[r["label"]] = labels.get(r["label"], 0) + 1
    return {"n": n, "ok": ok, "error": n - ok, "error_rate": round((n - ok) / n, 4) if n else None,
            "errors": errs, "labels": labels}


def main(argv=None):
    ap = argparse.ArgumentParser(description="call an OpenAI-compatible model and normalise predictions")
    ap.add_argument("--config", required=True)
    ap.add_argument("--rows", required=True, help="jsonl with id/question/evidence (or context)")
    ap.add_argument("--out", help="write predictions jsonl here")
    ap.add_argument("--dry-run", action="store_true", help="render requests only; no network")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--json-out")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    rows = []
    with open(a.rows, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    if a.limit:
        rows = rows[:a.limit]
    try:
        results = predict(rows, cfg, dry_run=a.dry_run)
    except PermissionError as e:
        rep = {"n": len(rows), "ok": 0, "error": len(rows),
               "error_rate": 1.0 if rows else None,
               "errors": {"g_remote_not_authorized": len(rows)}, "labels": {},
               "dry_run": bool(a.dry_run), "model": cfg["model"], "authorized": False,
               "message": str(e)}
        print(json.dumps(rep, ensure_ascii=False))
        return 3
    rep = summarize(results)
    rep["dry_run"] = bool(a.dry_run)
    rep["model"] = cfg["model"]
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            for r in results:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False))
    return 0 if rep["error"] == 0 or a.dry_run else 1


if __name__ == "__main__":
    sys.exit(main())
