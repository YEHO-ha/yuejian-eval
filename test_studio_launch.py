# -*- coding: utf-8 -*-
"""Regression tests for the Studio launch mechanism (start_studio.bat -> studio_server.main).

Covers: normal start + health, port conflict (strict), restart, Chinese/space dir,
missing dependency, and the port/health helpers.

Works in two modes:
  * source checkout  -> runs <repo>/tools/studio_server.py directly
  * installed wheel  -> set YJ_TEST_PKG_PATH=<target-dir> and runs -m yuejian_tools.studio_server
"""
import importlib
import json
import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = HERE
TMPROOT = os.path.join(os.path.dirname(REPO), "_tmp")
PKG = os.environ.get("YJ_TEST_PKG_PATH", "")


def _pkg_dir():
    if PKG and os.path.isdir(os.path.join(PKG, "yuejian_tools")):
        return PKG
    return None


def _base_cmd(port, extra=None):
    pkg = _pkg_dir()
    if pkg:
        cmd = [sys.executable, "-m", "yuejian_tools.studio_server"]
    else:
        cmd = [sys.executable, os.path.join(REPO, "tools", "studio_server.py")]
    cmd += ["--port", str(port), "--no-open"]
    if extra:
        cmd += list(extra)
    return cmd


def _env(home, cwd_repo=True):
    e = dict(os.environ)
    e["PYTHONPATH"] = _pkg_dir() or REPO
    e["PYTHONIOENCODING"] = "utf-8"
    e["YJ_STUDIO_HOME"] = home
    return e


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _in_use(port, timeout=0.3):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _health(port, timeout=1.0):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/health" % port, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def _wait(port, timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        h = _health(port)
        if h and h.get("ok") and h.get("app") == "yuejian-studio":
            return True
        time.sleep(0.15)
    return False


def _start(port, home, cwd=None, extra=None):
    return subprocess.Popen(_base_cmd(port, extra), cwd=cwd or TMPROOT, env=_env(home),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)


class LaunchTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(TMPROOT, exist_ok=True)
        self.home = os.path.join(TMPROOT, "launch_home_%d_%d" % (os.getpid(), int(time.time() * 1000) % 100000))
        os.makedirs(self.home, exist_ok=True)
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            try:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(timeout=10)
                    except Exception:
                        p.kill()
            except Exception:
                pass

    def _ss(self):
        try:
            return importlib.import_module("yuejian_tools.studio_server")
        except Exception:
            if REPO not in sys.path:
                sys.path.insert(0, REPO)
            return importlib.import_module("tools.studio_server")

    def test_helpers(self):
        ss = self._ss()
        port = _free_port()
        self.assertFalse(ss._port_in_use("127.0.0.1", port))
        self.assertFalse(ss._health_ok(port))
        self.assertEqual(ss._pick_free_port("127.0.0.1", port), port)

    def test_normal_start_health_and_index(self):
        port = _free_port()
        p = _start(port, self.home); self.procs.append(p)
        ok = _wait(port)
        if not ok:
            out, err = p.communicate(timeout=5)
            self.fail("server not healthy; rc=%s\nSTDOUT:%s\nSTDERR:%s" % (p.returncode, out, err))
        self.assertTrue(_in_use(port))
        with urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=5) as r:
            body = r.read().decode("utf-8", "replace")
            self.assertEqual(r.status, 200)
        self.assertIn("view-home", body)
        p.terminate(); p.wait(timeout=10)
        time.sleep(0.6)
        self.assertFalse(_in_use(port), "port not released after stop")

    def test_port_conflict_strict(self):
        # Occupy the port with a NON-Studio listener (a plain TCP socket), so the strict
        # branch ("occupied by another program") is exercised rather than the reuse branch.
        port = _free_port()
        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        blocker.bind(("127.0.0.1", port))
        blocker.listen(5)
        try:
            self.assertTrue(_in_use(port))
            b = subprocess.run(_base_cmd(port, ["--strict-port"]), cwd=TMPROOT, env=_env(self.home),
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
            self.assertEqual(b.returncode, 2, "rc=%s stdout=%s stderr=%s" % (b.returncode, b.stdout, b.stderr))
            self.assertIn("已被其他程序占用", b.stdout)
        finally:
            blocker.close()

    def test_graceful_shutdown_endpoint(self):
        port = _free_port()
        p = _start(port, self.home); self.procs.append(p)
        self.assertTrue(_wait(port))
        req = urllib.request.Request("http://127.0.0.1:%d/api/shutdown" % port, data=b"{}",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            self.assertEqual(r.status, 200)
        rc = p.wait(timeout=15)
        self.assertEqual(rc, 0, "process did not exit cleanly on /api/shutdown")
        time.sleep(0.6)
        self.assertFalse(_in_use(port), "port not released after shutdown")

    def test_restart_same_port(self):
        port = _free_port()
        p = _start(port, self.home); self.procs.append(p)
        self.assertTrue(_wait(port))
        p.terminate(); p.wait(timeout=10); time.sleep(0.6)
        self.assertFalse(_in_use(port))
        p2 = _start(port, self.home); self.procs.append(p2)
        self.assertTrue(_wait(port), "restart failed")

    def test_chinese_space_dir(self):
        d = os.path.join(TMPROOT, "中文 目录 空间")
        home = os.path.join(d, "home")
        os.makedirs(home, exist_ok=True)
        port = _free_port()
        p = _start(port, home, cwd=d); self.procs.append(p)
        ok = _wait(port)
        if not ok:
            out, err = p.communicate(timeout=5)
            self.fail("server failed in Chinese/space dir; rc=%s\nSTDOUT:%s\nSTDERR:%s" % (p.returncode, out, err))

    def test_missing_dependency(self):
        empty = os.path.join(TMPROOT, "no_pkg_dir")
        os.makedirs(empty, exist_ok=True)
        e = dict(os.environ)
        e["PYTHONPATH"] = ""
        e["PYTHONIOENCODING"] = "utf-8"
        r = subprocess.run([sys.executable, "-c", "import yuejian_tools.studio_server"],
                           cwd=empty, env=e, capture_output=True, text=True, timeout=30)
        if r.returncode == 0:
            self.skipTest("yuejian_tools is importable without PYTHONPATH in this interpreter")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ModuleNotFoundError", r.stderr + r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
