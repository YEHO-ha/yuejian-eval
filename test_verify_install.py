"""Fast guard for verify_install.py (does NOT run the heavy build+install; that's an operator step).

Locks the honest self-containment predicate and the script's wiring so a refactor can't silently
reintroduce network references or break the check.
"""
import os
import unittest

import verify_install as vi


class VerifyInstallPredicateTest(unittest.TestCase):
    def test_inline_script_and_style_allowed(self):
        ok, bad = vi._self_contained("<html><style>body{}</style><script>1</script></html>")
        self.assertTrue(ok)
        self.assertEqual(bad, [])

    def test_external_script_flagged(self):
        ok, bad = vi._self_contained('<html><script src="app.js"></script></html>')
        self.assertFalse(ok)
        self.assertIn("<script src", bad)

    def test_http_and_https_flagged(self):
        self.assertEqual(vi._self_contained('<a href="http://x">')[0], False)
        self.assertEqual(vi._self_contained('<a href="https://x">')[0], False)

    def test_iframe_flagged(self):
        self.assertEqual(vi._self_contained("<iframe src=x>")[0], False)

    def test_env_puts_site_on_pythonpath(self):
        e = vi._env("/tmp/site")
        self.assertEqual(e["PYTHONPATH"], "/tmp/site")

    def test_script_is_wired(self):
        self.assertTrue(callable(vi.main))
        self.assertTrue(os.path.isdir(vi.DATA), "packaged data dir missing: %s" % vi.DATA)
        self.assertTrue(vi.REPO.rstrip("\\/").endswith("yuejian-eval"))


if __name__ == "__main__":
    unittest.main()
