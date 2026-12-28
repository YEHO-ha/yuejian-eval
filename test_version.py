import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent


def _pyproject_version():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    return m.group(1)


class VersionExportTest(unittest.TestCase):
    def test_module_versions_exported_and_match_pyproject(self):
        import yuejian_eval
        import local_backend
        import span_backend
        v = _pyproject_version()
        self.assertEqual(yuejian_eval.__version__, v)
        self.assertEqual(local_backend.__version__, v)
        self.assertEqual(span_backend.__version__, v)

    def test_version_is_semver(self):
        import yuejian_eval
        self.assertRegex(yuejian_eval.__version__, r"^\d+\.\d+\.\d+([.-]?(rc|a|b)\d+)?$")

    def test_cli_reports_its_version(self):
        import subprocess
        import sys
        out = subprocess.run([sys.executable, str(ROOT / "yuejian_eval.py"), "--version"],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("yuejian-eval", out.stdout)
        self.assertIn(_pyproject_version(), out.stdout)


if __name__ == "__main__":
    unittest.main()
