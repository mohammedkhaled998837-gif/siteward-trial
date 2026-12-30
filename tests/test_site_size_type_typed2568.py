"""Typed size/establishment-type codes read as typed at site save.

Hand calc: the Size select carries the ITA codes 1/21/22/3 and
Establishment type 1/2/3. A typed size_code=2 (not a size code) or
establishment_type=9 must be refused naming the field and the
typed value with zero sites saved, never stored to fail at
year-end as "not chosen". Both wrong names both. Valid 21/1 saves
one site stored 21/1; editing it to banana is refused and 21
stays; editing to empty/empty saves ''/'' (not chosen).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "name": "Yard2568",
    "opened_date": "2028-01-01",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
    "size_code": "21",
    "establishment_type": "1",
}


class SiteSizeTypeTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sites(self) -> list[tuple[str, str]]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(
                "SELECT size_code, establishment_type FROM sites ORDER BY id"
            ).fetchall()
        finally:
            conn.close()

    def test_typed_non_code_refused_named_nothing_saved(self) -> None:
        status, _h, body = self.c.post("/sites", dict(SITE, size_code="2"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Size", body)
        self.assertIn("&#x27;2&#x27;", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sites(), [])
        status, _h, body = self.c.post("/sites", dict(SITE, establishment_type="9"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Establishment type", body)
        self.assertIn("&#x27;9&#x27;", body)
        self.assertEqual(self.sites(), [])
        # Both wrong at once: both named, still zero sites.
        status, _h, body = self.c.post(
            "/sites",
            dict(SITE, size_code="banana", establishment_type="gov"),
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("banana", body)
        self.assertIn("gov", body)
        self.assertEqual(self.sites(), [])
        # A whitespace-like control character around a valid code
        # is read as typed and named, never stripped into the code.
        status, _h, body = self.c.post("/sites", dict(SITE, size_code="\x0b21"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("U+000B", body)
        self.assertEqual(self.sites(), [])
        status, _h, body = self.c.post("/sites", dict(SITE, establishment_type="1\x85"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("U+0085", body)
        self.assertEqual(self.sites(), [])

    def test_valid_codes_save_and_edit_door_refuses(self) -> None:
        status, _h, body = self.c.post("/sites", SITE)
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.sites(), [("21", "1")])
        status, _h, body = self.c.post("/sites/1", dict(SITE, size_code="banana"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("banana", body)
        self.assertEqual(self.sites(), [("21", "1")])
        # Empty stays not chosen, as before.
        status, _h, body = self.c.post(
            "/sites/1", dict(SITE, size_code="", establishment_type="")
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.sites(), [("", "")])


if __name__ == "__main__":
    unittest.main()
