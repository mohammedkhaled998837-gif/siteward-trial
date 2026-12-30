"""Company form control characters refused by name.

Hand calc: name with NUL, contact with BEL and scope with ESC are
each refused naming the field and the U+ code, companies stay 0.
A clean company (Arabic name, tab in contact, newline in scope)
records, companies 1, scope keeps both lines. Editing its contact
to one with DEL is refused and the old contact is kept.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyControlCharTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def rows(self) -> list[tuple[str, str, str]]:
        conn = sqlite3.connect(self.db)
        found = conn.execute(
            "SELECT name, contact, scope FROM companies ORDER BY id"
        ).fetchall()
        conn.close()
        return [(str(a), str(b), str(c)) for a, b, c in found]

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "name": "SteelFix2252",
            "kind": "subcontractor",
            "contact": "Sam",
            "scope": "steel erection",
        }
        fields.update(over)
        status, _h, body = self.c.post("/companies", fields)
        return status, body

    def test_control_characters_refused_nothing_saved(self) -> None:
        for over, label, code in (
            ({"name": "Steel\x00Fix2252"}, "Company name", "U+0000"),
            ({"contact": "Sam\x07"}, "Contact", "U+0007"),
            ({"scope": "steel\x1berection"}, "Scope of work", "U+001B"),
        ):
            status, body = self.create(**over)
            self.assertTrue(status.startswith("200"), status)
            self.assertIn(label, body)
            self.assertIn(code, body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.rows(), [])

    def test_clean_company_records_and_edit_guard_holds(self) -> None:
        status, _body = self.create(
            name="شركة الصلب",
            contact="Sam\tWelder",
            scope="steel erection\nsecond line",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(len(self.rows()), 1)
        self.assertIn("second line", self.rows()[0][2])
        status, _h, body = self.c.post(
            "/companies/1/edit",
            {
                "name": "شركة الصلب",
                "kind": "subcontractor",
                "contact": "Sam\x7f",
                "scope": "steel erection",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Contact", body)
        self.assertIn("U+007F", body)
        self.assertEqual(self.rows()[0][1], "Sam\tWelder")


if __name__ == "__main__":
    unittest.main()
