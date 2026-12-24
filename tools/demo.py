"""One-command offline demo, run straight from the installed package.

Why: the README used to begin with `git clone <url>` - but this workbench is not published yet and the repo
is private, so that quick start could not work for anyone outside. This module makes the demo self-contained:
the fixture data ships inside the package, so after `pip install <wheel>` you can run

    python -m yuejian_tools.demo            # writes ./yuejian_demo/review.html and prints the numbers
    python -m yuejian_tools.demo --out D    # choose the output directory
    python -m yuejian_tools.demo --paths    # just print the bundled fixture paths

and see the same numbers we quote in the docs, with no network and no model.
"""
import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "demo")
FILES = ("examples.jsonl", "demo-a.jsonl", "demo-b.jsonl", "edits.json", "stress_pairs.jsonl")


def fixture_paths():
    """Absolute paths of the bundled fixtures (only the ones that exist)."""
    return {name: os.path.join(DATA, name) for name in FILES if os.path.exists(os.path.join(DATA, name))}


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def run_demo(out_dir=None, open_report=False):
    """Score the two demo prediction files and write an offline HTML review. Returns a summary dict."""
    import yuejian_eval as ye

    paths = fixture_paths()
    missing = [n for n in ("examples.jsonl", "demo-a.jsonl", "demo-b.jsonl") if n not in paths]
    if missing:
        raise SystemExit("bundled demo fixtures missing: %s (reinstall the package)" % ", ".join(missing))
    out_dir = out_dir or os.path.join(os.getcwd(), "yuejian_demo")
    os.makedirs(out_dir, exist_ok=True)
    html = os.path.join(out_dir, "review.html")
    if os.path.exists(html):
        os.remove(html)  # the CLI refuses to overwrite an existing report on purpose

    argv = [paths["examples.jsonl"], "--predictions", paths["demo-b.jsonl"],
            "--baseline", paths["demo-a.jsonl"], "--html", html, "--include-text", "--demo"]
    saved = sys.argv
    try:
        sys.argv = ["yuejian"] + argv          # yuejian_eval.main() parses sys.argv by design
        ye.main()
    except SystemExit as exc:  # the CLI exits 0/1 by design; 1 only when a gate fails
        if exc.code not in (0, None):
            raise SystemExit("demo scoring failed (exit %s)" % exc.code)
    finally:
        sys.argv = saved

    samples = _load(paths["examples.jsonl"])
    a = {r["id"]: r.get("relation") for r in _load(paths["demo-a.jsonl"])}
    b = {r["id"]: r.get("relation") for r in _load(paths["demo-b.jsonl"])}
    gold = {r["id"]: (r.get("reference") or {}).get("relation") for r in samples}
    fixed = [i for i in gold if a.get(i) != gold[i] and b.get(i) == gold[i]]
    broke = [i for i in gold if a.get(i) == gold[i] and b.get(i) != gold[i]]
    summary = {
        "n_samples": len(samples),
        "accuracy_a": round(sum(1 for i in gold if a.get(i) == gold[i]) / len(gold), 4),
        "accuracy_b": round(sum(1 for i in gold if b.get(i) == gold[i]) / len(gold), 4),
        "fixed": len(fixed), "broke": len(broke),
        "html": html, "fixtures": sorted(os.listdir(DATA)) if os.path.isdir(DATA) else [],
        "note": "demo predictions are synthetic; both runs have the same total score by construction",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the bundled offline demo (no network, no model).")
    ap.add_argument("--out", default=None, help="output directory (default ./yuejian_demo)")
    ap.add_argument("--paths", action="store_true", help="print bundled fixture paths and exit")
    ns = ap.parse_args(argv)
    if ns.paths:
        print(json.dumps(fixture_paths(), ensure_ascii=False, indent=2))
        return 0
    run_demo(ns.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
