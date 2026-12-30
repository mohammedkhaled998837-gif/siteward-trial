"""Settings trailing whitespace control characters refused by name.

A VT/FF/NEL at the start or end of the typed company legal name
or handover reason was stripped before the control-character
check, so it silently saved as the clean text instead of being
refused by name as an internal control character already is.
The guard reads each value as typed; tab and a two-line reason
still record, and a clean Arabic company name records whole.

Hand calc: poisoned company saves refused, settings unset,
tenure rows 0; one clean save records, tenure rows 1; poisoned
handover reasons refused, current manager unchanged, tenure
rows 1; clean two-line handover records, tenure rows 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_settings_control_chars2275 import BASE


class SettingsTrailingControlCharsTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(
        self, query: str, params: tuple[object, ...] = ()
    ) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def setting(self, key: str) -> str:
        rows = self.sql("SELECT value FROM settings WHERE key=?", (key,))
        return str(rows[0][0]) if rows else ""

    def test_trailing_company_name_refused_nothing_saved(self) -> None:
        for value, code in (("Quay2401\x0b", "U+000B"), ("\x85Quay2401", "U+0085")):
            status, _h, body = self.c.post("/settings", dict(BASE, company_name=value))
            self.assertTrue(status.startswith("200"), status)
            self.assertIn("Company legal name", body)
            self.assertIn(code, body)
            self.assertEqual(self.setting("company_name"), "")
            self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(0,)])

        status, _h, _b = self.c.post(
            "/settings",
            dict(
                BASE,
                company_name="شركة الرصيف للمقاولات",
                safety_manager_name="Layla\tMansour",
            ),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("company_name"), "شركة الرصيف للمقاولات")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(1,)])

    def test_trailing_handover_reason_refused(self) -> None:
        self.c.post("/settings", BASE)
        handover = {
            "form": "handover",
            "new_manager_name": "Omar Haddad",
            "effective_date": "2027-04-01",
            "reason": "Rotation",
            "reassign_open_actions": "no",
        }
        for value, code in (
            ("Rotation2401\x0c", "U+000C"),
            ("\x0bRotation2401", "U+000B"),
        ):
            status, _h, body = self.c.post("/settings", dict(handover, reason=value))
            self.assertTrue(status.startswith("200"), status)
            self.assertIn("Handover reason", body)
            self.assertIn(code, body)
            self.assertEqual(self.setting("safety_manager_name"), "Layla Mansour")
            self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(1,)])

        status, _h, _b = self.c.post(
            "/settings", dict(handover, reason="Rotation\nsecond line")
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("safety_manager_name"), "Omar Haddad")
        rows = self.sql("SELECT reason FROM manager_tenure ORDER BY id")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], "Rotation\nsecond line")


if __name__ == "__main__":
    unittest.main()
