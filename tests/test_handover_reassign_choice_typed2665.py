"""Handover reassign choice read as typed: an unoffered value or
a control character around yes/no is refused naming the field
and the typed value or its U+XXXX code, recording no handover
and moving no action. Clean yes moves open actions, no leaves
them."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HandoverReassignChoiceTypedTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 1, 15)))
        status, _h, body = self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Handover2665 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "safety_manager_name": "Amina2665",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Yard2665",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix rail2665",
                "site_id": "1",
                "owner": "Amina2665",
                "due_date": "2026-01-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def handover(self, reassign, name="Bilal2665", effective="2026-02-01"):
        return self.c.post(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": name,
                "effective_date": effective,
                "reason": "Rotation2665",
                "reassign_open_actions": reassign,
            },
        )

    def state(self):
        return (
            self.sql("SELECT name FROM manager_tenure WHERE effective_to=''"),
            self.sql("SELECT owner FROM actions"),
        )

    def test_poisoned_choice_refused_named_nothing_moves(self):
        for typed, named in (
            ("banana", "banana"),
            ("YES", "YES"),
            ("\x0byes", "U+000B"),
            ("no\x85", "U+0085"),
            ("yes\x0c", "U+000C"),
            ("<script>2665", "&lt;script&gt;2665"),
        ):
            status, _h, body = self.handover(typed)
            self.assertFalse(status.startswith("303"), (typed, status))
            self.assertIn(named, body, typed)
            self.assertIn("Nothing was saved", body, typed)
            self.assertEqual(self.state(), ([("Amina2665",)], [("Amina2665",)]), typed)
        status, _h, body = self.handover("")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("Choose whether", body)
        self.assertEqual(self.state(), ([("Amina2665",)], [("Amina2665",)]))

    def test_clean_yes_moves_and_no_leaves(self):
        status, _h, body = self.handover("yes")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.state(), ([("Bilal2665",)], [("Bilal2665",)]))
        status, _h, body = self.handover(
            "no", name="Carmen2665", effective="2026-03-01"
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.state(), ([("Carmen2665",)], [("Bilal2665",)]))


if __name__ == "__main__":
    unittest.main()
