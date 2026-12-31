# -*- coding: utf-8 -*-
"""Independent install verification for the P8 Agent 0.5 wheel.

Builds or accepts a wheel, installs it into a clean target with no deps, then
imports/runs Agent code with the source tree off sys.path.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

REPO = os.path.dirname(os.path.abspath(__file__))


def _run(args, cwd, env, timeout=300):
    return subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--wheel")
    args = ap.parse_args(argv)
    work = tempfile.mkdtemp(prefix="yj_agent_install_")
    dist = os.path.join(work, "dist")
    site = os.path.join(work, "site")
    os.makedirs(dist)
    os.makedirs(site)
    result = {"steps": {}, "ok": False}
    if args.wheel:
        wheel = os.path.abspath(args.wheel)
    else:
        p = _run([sys.executable, "-m", "pip", "wheel", ".", "--no-deps", "--no-build-isolation", "-w", dist],
                 REPO, dict(os.environ))
        wheels = [f for f in os.listdir(dist) if f.endswith(".whl")]
        if p.returncode or not wheels:
            result["error"] = "build_failed"
            result["stderr"] = p.stderr[-1000:]
            print(json.dumps(result, ensure_ascii=False))
            return 1
        wheel = os.path.join(dist, wheels[0])
    result["steps"]["wheel"] = {"path": os.path.basename(wheel), "bytes": os.path.getsize(wheel)}
    with zipfile.ZipFile(wheel) as z:
        names = z.namelist()
        result["steps"]["wheel"]["has_agent"] = "agent/__init__.py" in names
        result["steps"]["wheel"]["has_challenge"] = any("P8_CHALLENGE_100.json" in n for n in names)
        result["steps"]["wheel"]["contains_local_config"] = any("local_config.json" in n for n in names)
    p = _run([sys.executable, "-m", "pip", "install", "--no-deps", "--target", site, wheel],
             work, dict(os.environ))
    result["steps"]["install"] = {"rc": p.returncode}
    if p.returncode:
        result["error"] = "install_failed"
        result["stderr"] = p.stderr[-1000:]
        print(json.dumps(result, ensure_ascii=False))
        return 1
    env = dict(os.environ)
    env["PYTHONPATH"] = site
    env["PYTHONIOENCODING"] = "utf-8"
    for name, args in [
        ("import", [sys.executable, "-c", "import agent, yuejian_eval; print(agent.__version__, yuejian_eval.__version__)"]),
        ("agent_version", [sys.executable, "-m", "agent.cli", "--version"]),
        ("studio_help", [sys.executable, "-m", "agent.studio_server", "--help"]),
        ("cli_help", [sys.executable, "-m", "agent.cli", "--help"]),
    ]:
        q = _run(args, work, env)
        result["steps"][name] = {"rc": q.returncode, "stdout": q.stdout[-500:], "stderr": q.stderr[-500:]}
    result["ok"] = (result["steps"]["wheel"]["has_agent"] and
                    not result["steps"]["wheel"]["contains_local_config"] and
                    all(v.get("rc") == 0 for v in result["steps"].values()
                        if isinstance(v, dict) and "rc" in v))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
