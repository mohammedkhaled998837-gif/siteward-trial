"""Settings saved banner only for the redirect's own saved=1.

Hand calc: a fresh settings page where nothing was saved.
saved=0 and saved=no claim no save happened, so the page must
refuse by name naming the typed value and never show
"Settings saved."; saved=1 (the redirect target after a real
save) shows the banner; no saved value is the plain page.
"""

import os
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SettingsSavedBannerTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def page(self, query: str) -> tuple[str, str]:
        status, _headers, body = self.c.request("GET", f"/settings{query}")
        return status, body

    def test_typed_not_saved_refused_by_name_no_banner(self) -> None:
        for value in ("0", "no", "banana"):
            status, body = self.page(f"?saved={value}")
            self.assertTrue(status.startswith("400"), (value, status))
            self.assertIn(f"saved &#x27;{value}&#x27;", body)
            self.assertNotIn("Settings saved.", body)

    def test_saved_one_shows_banner(self) -> None:
        status, body = self.page("?saved=1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Settings saved.", body)

    def test_absent_saved_plain_page(self) -> None:
        status, body = self.page("")
        self.assertTrue(status.startswith("200"), status)
        self.assertNotIn("Settings saved.", body)


if __name__ == "__main__":
    unittest.main()
