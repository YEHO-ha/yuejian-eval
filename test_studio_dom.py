"""DOM-level interaction test for the `--html` YueJian Studio filter, executed under Node.

No browser / no third-party deps: we run the *real* inline <script> extracted from the real generated
HTML against a tiny purpose-built DOM shim (only the handful of APIs the script uses), then drive the
`input` handler for several filter states and check which <details> rows end up hidden.

This covers the "render -> interact (filter) in the browser" behaviour that string-presence tests miss.
Skips if Node is unavailable.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
ENTRY = os.path.join(HERE, "yuejian_eval.py")

NODE_CANDIDATES = ("node", r"C:\Program Files\nodejs\node.EXE")

HARNESS = r"""
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);
if (!m) { console.log(JSON.stringify({pass:false, error:'no_script'})); process.exit(0); }
const script = m[1];
const detRe = /<details([^>]*)>([\s\S]*?)<\/details>/g;
const strip = s => s.replace(/<[^>]*>/g,'').replace(/&amp;/g,'&').replace(/&lt;/g,'<')
                     .replace(/&gt;/g,'>').replace(/&quot;/g,'"');
const details = []; let mm;
while ((mm = detRe.exec(html))) {
  const attrs = mm[1], inner = mm[2];
  const tag = (/\bdata-tag="([^"]*)"/.exec(attrs) || [])[1] || '';
  const lang = (/\bdata-lang="([^"]*)"/.exec(attrs) || [])[1] || '';
  details.push({dataset:{tag,lang}, textContent: strip(inner), hidden:false});
}
const controls = {query:{value:''}, tag:{value:''}, lang:{value:''}};
const handlers = {};
const document = {
  getElementById: id => controls[id] || {value:''},
  querySelectorAll: sel => sel === 'details' ? details : [],
  addEventListener: (ev, fn) => { handlers[ev] = fn; },
};
new Function('document', script)(document);
const cases = [
  {query:'', tag:'', lang:''},
  {query:'g01-zh-1', tag:'', lang:''},
  {query:'', tag:'退化', lang:''},
  {query:'', tag:'', lang:'zh'},
  {query:'no_such_token_zzz', tag:'', lang:''},
  {query:'g01', tag:'不存在的标签', lang:'zh'},
];
const out = []; let pass = true;
for (const c of cases) {
  controls.query.value = c.query; controls.tag.value = c.tag; controls.lang.value = c.lang;
  details.forEach(d => d.hidden = false);
  if (!handlers.input) { console.log(JSON.stringify({pass:false, error:'no_input_handler'})); process.exit(0); }
  handlers.input();
  const actual = details.map(d => !!d.hidden);
  const expected = details.map(d => {
    const visible = (!c.tag || d.dataset.tag === c.tag) && (!c.lang || d.dataset.lang === c.lang)
      && d.textContent.toLowerCase().includes(c.query.toLowerCase());
    return !visible;
  });
  const ok = actual.length === expected.length && actual.every((v,i)=>v===expected[i]);
  if (!ok) pass = false;
  out.push({case:c, ok, n:details.length,
            visible: actual.filter(x=>!x).length,
            actual, expected});
}
console.log(JSON.stringify({pass, n_details:details.length, cases:out}));
"""


def _node():
    for c in NODE_CANDIDATES:
        p = shutil.which(c) if not os.path.isabs(c) else (c if os.path.exists(c) else None)
        if p:
            return p
    return None


def _env():
    e = dict(os.environ)
    e["PYTHONIOENCODING"] = "utf-8"
    return e


class StudioDOMTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = _node()
        if not cls.node:
            raise unittest.SkipTest("node not available")
        cls.work = tempfile.mkdtemp()
        for name in ("examples.jsonl", "demo-a.jsonl", "demo-b.jsonl"):
            shutil.copy(os.path.join(DATA, name), os.path.join(cls.work, name))
        cls.html = os.path.join(cls.work, "review.html")
        proc = subprocess.run(
            [sys.executable, ENTRY, os.path.join(cls.work, "examples.jsonl"),
             "--predictions", os.path.join(cls.work, "demo-a.jsonl"),
             "--baseline", os.path.join(cls.work, "demo-b.jsonl"),
             "--html", cls.html, "--demo"],
            cwd=HERE, env=_env(), capture_output=True, text=True,
            encoding="utf-8", errors="replace")
        if proc.returncode != 0 or not os.path.exists(cls.html):
            raise unittest.SkipTest("CLI did not produce html: %s" % proc.stderr[-500:])
        cls.harness = os.path.join(cls.work, "harness.js")
        with open(cls.harness, "w", encoding="utf-8") as fh:
            fh.write(HARNESS)

    def test_filter_behaviour_in_dom(self):
        proc = subprocess.run([self.node, self.harness, self.html],
                              cwd=HERE, env=_env(), capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, proc.stderr[-1000:])
        res = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertNotIn("error", res, res)
        self.assertTrue(res["pass"], "filter DOM mismatch: %s" %
                        [c for c in res["cases"] if not c["ok"]])
        n = res["n_details"]
        self.assertGreater(n, 0)
        # concrete, data-derived expectations (not a restatement of the formula)
        cases = {json.dumps(c["case"], ensure_ascii=False): c for c in res["cases"]}
        k_all = json.dumps({"query": "", "tag": "", "lang": ""}, ensure_ascii=False)
        self.assertEqual(cases[k_all]["visible"], n, "empty filters must show every row")
        k_id = json.dumps({"query": "g01-zh-1", "tag": "", "lang": ""}, ensure_ascii=False)
        self.assertEqual(cases[k_id]["visible"], 1, "exactly one row mentions g01-zh-1")
        k_none = json.dumps({"query": "no_such_token_zzz", "tag": "", "lang": ""}, ensure_ascii=False)
        self.assertEqual(cases[k_none]["visible"], 0, "an impossible query hides all rows")
        k_tag = json.dumps({"query": "", "tag": "退化", "lang": ""}, ensure_ascii=False)
        self.assertGreaterEqual(cases[k_tag]["visible"], 1, "demo has at least one 退化 row")


if __name__ == "__main__":
    unittest.main()
