"""Settings control characters refused by name.

The Settings text fields are length-capped, but character class
was guarded nowhere: canonicalisation strips invisible format
characters and collapses whitespace only, so a company legal name
with a NUL byte and a safety manager name with BEL stored whole --
printed on the 300A and the ITA file and carried by issued
reports, and a manager name with a control byte splitting
identity from the same manager typed cleanly. The handover form
had the same hole in the new manager name and the reason. Each is
refused naming the field and the character code, saving nothing.
Tab is whitespace and records; a two-line handover reason and an
Arabic company name record as before.

Hand calc: poisoned first saves refused, settings unset, tenure
rows 0; one clean save (Arabic company, tab in manager name)
records, tenure rows 1; poisoned handovers refused, current
manager unchanged, tenure rows 1; clean handover with a two-line
reason records, tenure rows 2, reason keeps both lines.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BASE = {
    "rule_set": "US-OSHA-1904",
    "company_name": "Quay Builders Ltd",
    "import_date_format": "DMY",
    "hours_grain": "worker",
    "trir_numerator": "HIJ",
    "safety_manager_name": "Layla Mansour",
    "safety_manager_since": "2027-01-01",
    "training_alert_horizon_days": "45",
    "hot_work_fire_watch_minutes": "30",
}


class SettingsControlCharsTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def setting(self, key):
        rows = self.sql("SELECT value FROM settings WHERE key=?", (key,))
        return rows[0][0] if rows else ""

    def test_control_characters_refused_nothing_saved(self):
        for field, value, label, code in (
            ("company_name", "Quay\x00Builders", "Company legal name", "U+0000"),
            (
                "safety_manager_name",
                "Layla\x07Mansour",
                "Safety manager name",
                "U+0007",
            ),
        ):
            status, _h, body = self.c.post("/settings", dict(BASE, **{field: value}))
            self.assertTrue(status.startswith("200"), (field, status))
            self.assertIn(label, body)
            self.assertIn(code, body)
            self.assertEqual(self.setting("company_name"), "")
            self.assertEqual(self.setting("safety_manager_name"), "")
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
        self.assertEqual(self.setting("safety_manager_name"), "Layla Mansour")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(1,)])

    def test_handover_control_characters_refused(self):
        self.c.post("/settings", BASE)
        handover = {
            "form": "handover",
            "new_manager_name": "Omar Haddad",
            "effective_date": "2027-04-01",
            "reason": "Rotation",
            "reassign_open_actions": "no",
        }
        for field, value, label, code in (
            ("new_manager_name", "Omar\x1bHaddad", "New safety manager name", "U+001B"),
            ("reason", "Rota\x7ftion", "Handover reason", "U+007F"),
        ):
            status, _h, body = self.c.post(
                "/settings", dict(handover, **{field: value})
            )
            self.assertTrue(status.startswith("200"), (field, status))
            self.assertIn(label, body)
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
