"""Docs must not drift from the package version / shipped tools."""
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def _read(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return fh.read()


def _version():
    txt = _read("pyproject.toml")
    m = re.search(r'^version\s*=\s*"([^"]+)"', txt, re.M)
    return m.group(1)


class DocsConsistencyTest(unittest.TestCase):
    def test_readme_and_model_card_version_match_pyproject(self):
        v = _version()
        readme = _read("README.md")
        self.assertIn("v" + v, readme, "README must show current version v%s" % v)
        self.assertNotIn("v0.3.0", readme, "README still mentions old v0.3.0")
        card = _read("MODEL_CARD.md")
        self.assertIn("v" + v, card, "MODEL_CARD must show current version v%s" % v)

    def test_readme_indexes_key_tools(self):
        readme = _read("README.md")
        for tool in ("calib_check.py", "threshold_transfer.py", "service_preflight.py",
                     "lang_report.py", "repro_audit.py", "paired_test.py", "power.py"):
            self.assertIn(tool, readme, "README tools index missing %s" % tool)


if __name__ == "__main__":
    unittest.main()
