"""Company trailing control characters refused by name.

Hand calc: name ending VT, contact ending FF, scope starting NEL
and scope ending VT are each refused naming the field and the U+
code, companies stay 0. A clean company (Arabic name, tab in
contact, two-line scope) records, companies 1. Editing its contact
to one ending FF is refused and the old contact is kept.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyTrailingControlCharTests(unittest.TestCase):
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
            "name": "SteelFix2382",
            "kind": "subcontractor",
            "contact": "Sam2382",
            "scope": "steel erection",
        }
        fields.update(over)
        status, _h, body = self.c.post("/companies", fields)
        return status, body

    def test_trailing_control_characters_refused_nothing_saved(
        self,
    ) -> None:
        for over, label, code in (
            ({"name": "SteelFix2382\x0b"}, "Company name", "U+000B"),
            ({"contact": "Sam2382\x0c"}, "Contact", "U+000C"),
            ({"scope": "\x85steel2382"}, "Scope of work", "U+0085"),
            ({"scope": "steel2382\x0b"}, "Scope of work", "U+000B"),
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
                "contact": "Sam2382\x0c",
                "scope": "steel erection",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Contact", body)
        self.assertIn("U+000C", body)
        self.assertEqual(self.rows()[0][1], "Sam\tWelder")


if __name__ == "__main__":
    unittest.main()
