"""First safety manager entry obeys the manager rules.

Recording the first manager in the general Settings form makes that
person the current manager at once, so the effective-from date gets
the same one-year-ahead limit the handover form enforces, and the
stored spelling is canonical (NFC, invisible-format characters
removed, single spaces) exactly as a handover stores it. Hand calc:
today 2027-04-15 + 366 days = 2028-04-15 (allowed boundary);
2028-04-16 and 2099-01-01 are refused by name, saving nothing.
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
    "company_name": "First Co",
    "import_date_format": "DMY",
    "hours_grain": "worker",
    "trir_numerator": "HIJ",
}


class FirstManager2083Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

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

    def post_manager(self, name, since):
        return self.c.post(
            "/settings",
            dict(BASE, safety_manager_name=name, safety_manager_since=since),
        )

    def test_far_future_since_refused_nothing_saved(self):
        status, _h, body = self.post_manager("Layla Mansour", "2099-01-01")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2099-01-01", body)
        self.assertIn("year", body.lower())
        self.assertEqual(self.setting("safety_manager_name"), "")
        self.assertEqual(self.setting("safety_manager_since"), "")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(0,)])

    def test_boundary_366_days_allowed_next_day_refused(self):
        status, _h, body = self.post_manager("Layla Mansour", "2028-04-16")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2028-04-16", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(0,)])
        status, _h, _b = self.post_manager("Layla Mansour", "2028-04-15")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("safety_manager_since"), "2028-04-15")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(1,)])

    def test_first_name_stored_canonical(self):
        status, _h, _b = self.post_manager("Layla\u2060  Mansour", "2027-04-01")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("safety_manager_name"), "Layla Mansour")
        self.assertEqual(
            self.sql("SELECT name, effective_from FROM manager_tenure"),
            [("Layla Mansour", "2027-04-01")],
        )

    def test_first_entry_correction_canonical_and_date_limited(self):
        self.post_manager("Layla Mansour", "2027-04-01")
        # Variant spelling of the same person: still one tenure row,
        # stored canonically, not a falsified rename.
        status, _h, _b = self.post_manager("Layla\u200b Mansour", "2027-04-02")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT name, effective_from FROM manager_tenure"),
            [("Layla Mansour", "2027-04-02")],
        )
        # Moving the start decades out is refused; old date kept.
        status, _h, body = self.post_manager("Layla Mansour", "2099-01-01")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2099-01-01", body)
        self.assertEqual(self.setting("safety_manager_since"), "2027-04-02")
        self.assertEqual(
            self.sql("SELECT effective_from FROM manager_tenure"),
            [("2027-04-02",)],
        )


if __name__ == "__main__":
    unittest.main()
