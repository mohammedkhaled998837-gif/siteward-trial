"""Blank/control settings saved value in the address, read as typed.

Hand calc: a fresh settings page where nothing was saved. A present
blank saved value (empty, space-only, tab-only) claims nothing, so
it is refused by name naming the blank saved value, never silently
the plain page. A control character (VT, NEL, ESC) in the typed
saved value is refused naming the field and its U+XXXX code. No
refusal shows the "Settings saved." banner. Absence is the plain
page; saved=1 (the redirect after a real save) shows the banner.
"""

import os
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SettingsSavedBlankTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def page(self, query: str) -> tuple[str, str]:
        status, _headers, body = self.c.request("GET", f"/settings{query}")
        return status, body

    def test_blank_saved_refused_by_name_no_banner(self) -> None:
        for query in ("?saved=", "?saved=%20", "?saved=%09"):
            status, body = self.page(query)
            self.assertTrue(status.startswith("400"), (query, status))
            self.assertIn("saved", body)
            self.assertIn("blank", body)
            self.assertNotIn("Settings saved.", body)

    def test_control_saved_refused_naming_code_no_banner(self) -> None:
        cases = (
            ("?saved=%0B1", "U+000B"),
            ("?saved=1%C2%85", "U+0085"),
            ("?saved=%1B", "U+001B"),
        )
        for query, code in cases:
            status, body = self.page(query)
            self.assertTrue(status.startswith("400"), (query, status))
            self.assertIn("saved", body)
            self.assertIn(code, body)
            self.assertNotIn("Settings saved.", body)

    def test_absent_and_saved_one_as_before(self) -> None:
        status, body = self.page("")
        self.assertTrue(status.startswith("200"), status)
        self.assertNotIn("Settings saved.", body)
        status, body = self.page("?saved=1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Settings saved.", body)


if __name__ == "__main__":
    unittest.main()
