// Minimal DOM shim harness: executes the EXACT inline <script> the Studio server serves, against the
// REAL running Python server (native fetch), and reads back the page's own SELFTEST result.
// No browser binary, no third-party packages. Usage: node studio_dom_harness.js http://127.0.0.1:PORT
const vm = require('vm');

const BASE = process.argv[2];
if (!BASE) { console.error('usage: node studio_dom_harness.js <base-url>'); process.exit(2); }

(async () => {
  const html = await (await fetch(BASE + '/')).text();
  // grab the last <script>...</script> block (the app script)
  const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
  if (!scripts.length) { console.error('NO_SCRIPT'); process.exit(3); }
  const appScript = scripts[scripts.length - 1][1];

  // ---- DOM shim ----
  const els = {};
  function mkEl(id) {
    return {
      id, value: '', textContent: '', innerHTML: '', checked: false, onclick: null,
      style: {}, dataset: {}, classList: { add() {}, remove() {} },
      appendChild() {}, setAttribute() {}, addEventListener() {},
    };
  }
  function q(sel) {
    // '#id'
    if (sel[0] === '#') { const id = sel.slice(1); return els[id] || (els[id] = mkEl(id)); }
    return mkEl(sel);
  }
  function qAll(sel) {
    // count rows / highlights on #out innerHTML
    const outEl = els['out'] || els['#out'];
    const out = outEl ? outEl.innerHTML : '';
    let n = 0;
    if (sel.indexOf('tr') >= 0) n = (out.match(/<tr/gi) || []).length;
    else if (sel.indexOf('.hl') >= 0) n = (out.match(/class="hl"/g) || []).length;
    const arr = new Array(n).fill(0);
    arr.forEach = Array.prototype.forEach.bind(arr);
    return arr;
  }
  const documentShim = {
    querySelector: q, querySelectorAll: qAll,
    getElementById: (id) => els[id] || (els[id] = mkEl(id)),
    createElement: () => mkEl('a'),
    addEventListener() {},
  };
  const sandbox = {
    console, JSON, Math, Date, Object, Array, String, Number, Boolean, RegExp, Error,
    setTimeout, Promise,
    document: documentShim,
    location: { search: '?selftest=1', href: BASE + '/?selftest=1' },
    fetch: (u, o) => fetch(/^https?:/.test(u) ? u : BASE + u, o),
    Blob: class { constructor() {} },
    URL: { createObjectURL: () => 'blob:x' },
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;

  vm.createContext(sandbox);
  try {
    vm.runInContext(appScript, sandbox, { timeout: 20000 });
  } catch (e) {
    console.log('SCRIPT_ERR ' + (e && e.message || e));
    process.exit(4);
  }
  // wait for async selftest to populate #selftest
  const deadline = Date.now() + 15000;
  let txt = '';
  while (Date.now() < deadline) {
    txt = (els['selftest'] && els['selftest'].textContent) || '';
    if (txt && (txt.startsWith('SELFTEST ') || txt.startsWith('SELFTEST_ERR'))) break;
    await new Promise(r => setTimeout(r, 100));
  }
  console.log(txt || 'NO_SELFTEST_OUTPUT');
  process.exit(txt.startsWith('SELFTEST ') ? 0 : 5);
})();
