"""Clearing a first manager entry must not lose the next manager.

Expected by hand: record Mona Adel from 2026-01-01 (first entry,
one tenure row), clear both fields (the form says enter both or
neither, so no manager is recorded and the history shows no
blank current tenure), then record Sara Nour from 2026-06-01.
Settings then name Sara as current manager, and the tenure
history holds exactly her one row: Sara Nour from 2026-06-01,
still open. Nothing else is in the history.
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
}


class ManagerBlankTenureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))

    def tearDown(self):
        os.unlink(self.db)

    def post_manager(self, name, since):
        return self.c.post(
            "/settings",
            dict(BASE, safety_manager_name=name, safety_manager_since=since),
        )

    def tenure(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT name, effective_from, effective_to FROM manager_tenure"
        ).fetchall()
        conn.close()
        return rows

    def test_cleared_first_entry_then_new_manager_in_history(self):
        status, _h, _b = self.post_manager("Mona Adel", "2026-01-01")
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.post_manager("", "")
        self.assertTrue(status.startswith("303"), status)
        _status, _h, body = self.c.request("GET", "/settings")
        self.assertNotIn("— from  (current)", body)
        status, _h, _b = self.post_manager("Sara Nour", "2026-06-01")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.tenure(), [("Sara Nour", "2026-06-01", "")])
        _status, _h, body = self.c.request("GET", "/settings")
        self.assertIn("Sara Nour — from 2026-06-01 (current)", body)


if __name__ == "__main__":
    unittest.main()
