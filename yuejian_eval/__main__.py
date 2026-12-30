import argparse
from html import escape
import json
from pathlib import Path

from . import __version__, audit, compare, evaluate


def report(result):
    def metric(value):
        return "—" if value is None else f"{value:.1%}"

    def table(headings, rows):
        header = "".join(f"<th>{escape(h)}</th>" for h in headings)
        body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row)
                       + "</tr>" for row in rows)
        return f"<section><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></section>"

    metrics = []
    for name in (None, *result["before"]["languages"]):
        for side in ("before", "after"):
            run = result[side]
            s = run["overall"] if name is None else run["languages"][name]
            metrics.append(["All" if name is None else "lang: " + name, side, f"{s['completed']}/{s['total']}",
                            metric(s["accuracy_completed"]), metric(s["macro_f1"]),
                            metric(s["character_f1"]), s["missing"], s["failed"], s["abstained"]])
    order = ("regression", "fixed", "incomplete", "still_wrong", "kept_correct")
    cases = sorted(result["cases"], key=lambda x: order.index(x["change"]))
    cards = "".join(f"<div>{k.replace('_', ' ')}<b>{result['changes'].get(k, 0)}</b></div>"
                    for k in order)
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Run comparison · YueJian Eval</title><style>
body{margin:4% auto;padding:0 4%;max-width:1080px;color:#152b41;background:#f4f7fa;font:16px/1.5 system-ui}
small{font-weight:700;letter-spacing:2px;color:#146b65}h1{font-size:2.3em;margin:.25em 0}
article{display:flex;flex-wrap:wrap;gap:.7em}div,section{background:white;border:1px solid #dce5ed;border-radius:10px}
div{flex:1;padding:1em;text-transform:capitalize}b{display:block;font-size:2em}
div:first-child b{color:#ad3129}div:nth-child(2) b{color:#146b65}
section{overflow:auto}table{width:100%;border-collapse:collapse;text-align:left;white-space:nowrap}
td,th{padding:.7em 1em;border-bottom:1px solid #edf1f5}th{background:#203952;color:white}
tr:hover{background:#edf8f7}p{color:#4c6375}</style>
<small>YUEJIAN EVAL / OFFLINE</small><h1>Run comparison</h1>
<p>Relation changes on the same reference set. Incomplete pairs are counted separately.</p>
<article>""" + cards + "</article><h2>Quality by language</h2>" + table(
        ["Scope", "Run", "Completed", "Accuracy", "Macro F1", "Char F1", "Missing", "Failed", "Abstained"],
        metrics) + """<p>Scores use completed rows. A dash means undefined or missing class coverage.</p>
<h2>Case review</h2>""" + table(
        ["Change", "ID", "Language", "Reference", "Before", "After", "Span changed"],
        [[r[k] if r[k] is not None else "—" for k in
          ("change", "id", "lang", "reference", "before", "after", "span_changed")]
         for r in cases]) + "</html>"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate evidence-grounded predictions offline")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(required=True)
    for fn, args in [(audit, ["data"]), (evaluate, ["data", "predictions"]),
                     (compare, ["data", "before", "after"])]:
        sub = commands.add_parser(fn.__name__)
        sub.set_defaults(fn=fn, fields=args)
        for field in args:
            sub.add_argument(field)
        if fn == compare:
            sub.add_argument("--html", type=Path, help="create a new offline HTML report")
    opts = parser.parse_args(argv)
    try:
        result = opts.fn(*(getattr(opts, k) for k in opts.fields))
        if getattr(opts, "html", None):
            with opts.html.open("x", encoding="utf-8") as out:
                out.write(report(result))
        print(json.dumps(result, indent=2))
    except FileExistsError:
        parser.error("report already exists, choose a new path")
    except OSError:
        parser.error("cannot read input or create report")
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

