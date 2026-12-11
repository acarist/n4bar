"""Translation layer tests: language detection, catalog lookup, catalog completeness."""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from n4bar import i18n  # noqa: E402


class I18nTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_detect_language(self):
        with mock.patch.dict(os.environ, {"N4BAR_LANG": "", "LANGUAGE": "", "LC_ALL": "", "LC_MESSAGES": "", "LANG": "tr_TR.UTF-8"}):
            self.assertEqual(i18n.detect_language(), "tr")
        with mock.patch.dict(os.environ, {"N4BAR_LANG": "", "LANGUAGE": "de_DE:en", "LC_ALL": "", "LC_MESSAGES": "", "LANG": "tr_TR.UTF-8"}):
            self.assertEqual(i18n.detect_language(), "de")
        with mock.patch.dict(os.environ, {"N4BAR_LANG": "en", "LANGUAGE": "", "LC_ALL": "", "LC_MESSAGES": "", "LANG": "tr_TR.UTF-8"}):
            self.assertEqual(i18n.detect_language(), "en")
        with mock.patch.dict(os.environ, {"N4BAR_LANG": "", "LANGUAGE": "", "LC_ALL": "", "LC_MESSAGES": "", "LANG": "C.UTF-8"}):
            self.assertEqual(i18n.detect_language(), "en")

    def test_catalog_lookup_and_fallback(self):
        self.assertEqual(i18n.set_language("tr"), "tr")
        self.assertEqual(i18n._("Save and apply"), "Kaydet ve Uygula")
        self.assertEqual(i18n._("Key {n}").format(n=3), "Tuş 3")
        self.assertEqual(i18n._("string without translation"), "string without translation")
        self.assertEqual(i18n.set_language("xx"), "en")      # unknown -> English
        self.assertEqual(i18n._("Save and apply"), "Save and apply")
        self.assertIn("tr", i18n.available_languages())

    def test_catalogs_complete(self):
        """Every _() string in the sources has a Turkish translation (tools/i18n_update.py --check)."""
        before = {fn: open(os.path.join(i18n.LOCALE_DIR, fn), "rb").read() for fn in os.listdir(i18n.LOCALE_DIR) if fn.endswith(".json")}
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "i18n_update.py"), "--check"],
                           capture_output=True, text=True, cwd=ROOT)
        after = {fn: open(os.path.join(i18n.LOCALE_DIR, fn), "rb").read() for fn in before}
        for fn, data in before.items():          # never leave a test run's changes behind
            if after[fn] != data:
                open(os.path.join(i18n.LOCALE_DIR, fn), "wb").write(data)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(after, before, "tools/i18n_update.py changed a catalog; run it and commit the regenerated file")


if __name__ == "__main__":
    unittest.main()
