"""Packaging contract: an installable wheel must actually carry the code and data it advertises.

These tests exist because "it works from the source tree" hides two classic failures:
  * a module that the CLI imports is missing from the wheel (excluded package / stale py-modules),
  * data the smoke gates read is missing (package-data glob does not match the real files).
They also pin the metadata a PyPI user needs and the zero-dependency promise of the core.
"""
import glob
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def _pyproject():
    path = os.path.join(HERE, "pyproject.toml")
    text = open(path, encoding="utf-8").read()
    try:
        import tomllib
        return tomllib.loads(text), text
    except Exception:
        return None, text


class PyprojectTest(unittest.TestCase):
    def setUp(self):
        self.data, self.text = _pyproject()

    def _need(self, key):
        """Read a top-level [project] key, tolerating Python 3.10 (no tomllib)."""
        if self.data is not None:
            if key == "urls":
                return self.data.get("project", {}).get("urls")
            return self.data["project"][key]
        if key == "urls":
            # urls live in their own table, not under [project]
            if "[project.urls]" not in self.text:
                self.fail("missing [project.urls]")
            return True
        if not re.search(r"(?m)^%s\s*=" % re.escape(key), self.text):
            self.fail("missing project key: " + key)
        return True

    def test_required_metadata_present(self):
        for key in ("name", "version", "description", "readme", "requires-python", "license",
                    "authors", "keywords", "classifiers", "urls"):
            self.assertTrue(self._need(key), key)
        if self.data is not None:
            self.assertEqual(self.data["project"]["name"], "yuejian-eval")
            self.assertGreaterEqual(len(self.data["project"]["classifiers"]), 5)
            self.assertTrue(any(c.startswith("License ::") for c in self.data["project"]["classifiers"]))
        else:
            self.assertIn('name = "yuejian-eval"', self.text)
            self.assertIn("License ::", self.text)
            self.assertIn("[project.urls]", self.text)

    def test_version_is_consistent_everywhere(self):
        # Engine modules are frozen at RC7-R2.1.1 (0.6.0rc1); the package
        # metadata may advance for an Agent candidate without touching them.
        for name in ("yuejian_eval.py", "local_backend.py", "span_backend.py"):
            text = open(os.path.join(HERE, name), encoding="utf-8").read()
            self.assertIn('__version__ = "0.6.0rc1"', text, name)
        self.assertEqual(self.data["project"]["version"] if self.data is not None else
                         re.search(r'(?m)^version = "([^"]+)"', self.text).group(1),
                         "0.7.0rc1")

    def test_ml_dependencies_are_optional(self):
        if self.data is not None:
            proj = self.data["project"]
            self.assertNotIn("dependencies", proj)
            self.assertIn("ml", proj.get("optional-dependencies", {}))
        else:
            self.assertIsNone(re.search(r"(?m)^dependencies\s*=", self.text),
                              "core must not declare required dependencies")
            self.assertIn("[project.optional-dependencies]", self.text)
            self.assertRegex(self.text, r"ml\s*=\s*\[\s*\"torch")

    def test_script_entry_points_resolve(self):
        if self.data is not None:
            scripts = self.data["project"].get("scripts", {})
        else:
            block = re.search(r"\[project\.scripts\](.*?)(?=\n\[|\Z)", self.text, re.S)
            scripts = dict(re.findall(r'(?m)^(\S+)\s*=\s*"([^"]+)"', block.group(1))) if block else {}
        self.assertTrue(scripts)
        for name, target in scripts.items():
            module = target.split(":")[0]
            module_path = module.replace(".", os.sep)
            self.assertTrue(os.path.exists(os.path.join(HERE, module_path + ".py")) or
                            os.path.exists(os.path.join(HERE, module_path, "__init__.py")),
                            (name, module))


class PackageContentTest(unittest.TestCase):
    def test_every_tool_module_is_listed_once(self):
        tools_dir = os.path.join(HERE, "tools")
        mods = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(tools_dir, "*.py")))
        self.assertTrue(mods)
        self.assertEqual(len(mods), len(set(mods)))

    def test_every_data_file_is_covered_by_a_glob(self):
        _, text = _pyproject()
        m = re.search(r"package-data\][^\[]*?yuejian_tools\s*=\s*\[(.*?)\]", text, re.S)
        self.assertIsNotNone(m, "no package-data block for yuejian_tools")
        globs = re.findall(r'"([^"]+)"', m.group(1))
        self.assertIn("data/stress_tasks/*", globs)
        data_root = os.path.join(HERE, "tools", "data")
        for path in glob.glob(os.path.join(data_root, "**", "*"), recursive=True):
            if os.path.isdir(path):
                continue
            rel = os.path.relpath(path, os.path.join(HERE, "tools")).replace(os.sep, "/")
            covered = any(re.fullmatch(g.replace("*", "[^/]*").replace(".", r"\."), rel) for g in globs)
            self.assertTrue(covered, "not shipped by package-data: " + rel)

    def test_root_modules_imported_by_tools_are_packaged(self):
        """0.5.26: `labels` was absent from py-modules, so an *installed* wheel crashed with
        ModuleNotFoundError while the source tree worked (repo root on sys.path). Every root
        module a packaged tool imports must be declared, or the wheel is broken for users."""
        _, text = _pyproject()
        m = re.search(r"py-modules\s*=\s*\[(.*?)\]", text, re.S)
        self.assertIsNotNone(m, "no py-modules list in pyproject")
        declared = set(re.findall(r'"([^"]+)"', m.group(1)))
        root_mods = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(HERE, "*.py"))}
        root_mods = {n for n in root_mods if not n.startswith("test_")}
        self.assertIn("labels", declared)
        imported = set()
        for path in glob.glob(os.path.join(HERE, "tools", "*.py")):
            src = open(path, encoding="utf-8").read()
            for mod in re.findall(r"(?m)^\s*(?:from|import)\s+([A-Za-z_][\w]*)", src):
                if mod in root_mods:
                    imported.add(mod)
        self.assertTrue(imported, "no tool imports a root module? scan is broken")
        missing = imported - declared
        self.assertFalse(missing, "root modules imported by tools but missing from py-modules: %s"
                         % sorted(missing))

    def test_tools_import_without_third_party(self):
        """A packaged tool must import cleanly on a machine with no ML stack installed."""
        import importlib
        import sys
        tools_dir = os.path.join(HERE, "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        heavy = {"torch", "transformers", "numpy", "pandas"}
        saved = {k: v for k, v in sys.modules.items() if k in heavy}
        for k in heavy:
            sys.modules.pop(k, None)
        for name in ("task_stress", "calib_report", "aggregate_audit", "stress_build", "stress_report"):
            importlib.import_module(name)
        self.assertFalse(heavy & set(sys.modules), "a core tool pulled in a heavy dependency at import")
        sys.modules.update(saved)


if __name__ == "__main__":
    unittest.main()
