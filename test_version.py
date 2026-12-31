import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent


def _pyproject_version():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    return m.group(1)


class VersionExportTest(unittest.TestCase):
    def test_engine_modules_keep_frozen_version(self):
        # P8: the frozen evaluation engine must keep byte-identical RC7-R2.1.1
        # files; the package/Agent version may advance independently.
        import yuejian_eval
        import local_backend
        import span_backend
        self.assertEqual(yuejian_eval.__version__, "0.6.0rc1")
        self.assertEqual(local_backend.__version__, "0.6.0rc1")
        self.assertEqual(span_backend.__version__, "0.6.0rc1")

    def test_package_and_agent_versions_match_docs(self):
        import agent
        self.assertEqual(_pyproject_version(), "1.0.0b1")
        self.assertEqual(agent.__version__, "1.0.0b1")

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
        self.assertIn("0.6.0rc1", out.stdout)


if __name__ == "__main__":
    unittest.main()
