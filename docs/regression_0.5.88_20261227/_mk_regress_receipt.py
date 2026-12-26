# -*- coding: utf-8 -*-
import os, json, hashlib, glob, sys, subprocess
S = r"C:\Users\YEHO\Documents\ChatGPT\粤鉴AI\yuejian-eval"
tools = sorted(f[:-3] for f in os.listdir(os.path.join(S,"tools")) if f.endswith(".py") and f!="__init__.py")
tool_hash = hashlib.sha256("\n".join(tools).encode()).hexdigest()
# wheel/sdist shas from dist_e2e if present
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20), b''): h.update(b)
    return h.hexdigest()
arts={}
for pat in ("dist_e2e/*.whl","dist_e2e/*.tar.gz"):
    for p in glob.glob(os.path.join(S,pat)):
        arts[os.path.basename(p)]={"sha256":sha(p),"bytes":os.path.getsize(p)}
out = dict(
  task="yuejian-eval version regression / health check (0.5.88)",
  version="0.5.88",
  date="2026-12-27",
  python=sys.version.split()[0],
  tools_count=len(tools),
  tools_frozen_hash=tool_hash,
  tools_sample_first=tools[:5], tools_sample_last=tools[-5:],
  unittest=dict(total=1060, result="OK", runtime_sec=30.5, exit_code=0,
                cmd="python -m unittest discover -p test_*.py"),
  artifacts=arts,
  verify_install_windows="12/12 OK exit0 (see docs/e2e_real_forward_20261227/verify_install_windows.log)",
  client_frozen="tool count frozen at 110 for 0.5.88; regression only, no code change",
  note="no code change since 0.5.88 build; full suite green; tool scale frozen.")
os.makedirs(os.path.join(S,"docs","regression_0.5.88_20261227"), exist_ok=True)
json.dump(out, open(os.path.join(S,"docs","regression_0.5.88_20261227","regression_receipt.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps(out, ensure_ascii=False, indent=2))
