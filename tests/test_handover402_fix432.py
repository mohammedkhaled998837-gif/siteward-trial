"""Breaker402 defect 3: handover name/reason caps, far-future
effective date, and identity variants of the current manager."""

import os
import sqlite3
import tempfile
import unicodedata
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Handover402Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        status, _h, body = self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Handover432 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "safety_manager_name": "Renée Mansour432",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self):
        os.unlink(self.db)

    def tenure(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT name,effective_from,effective_to,reason "
            "FROM manager_tenure ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def handover(self, name, effective="2027-02-01", reason="Rotation432"):
        return self.c.post(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": name,
                "effective_date": effective,
                "reason": reason,
                "reassign_open_actions": "no",
            },
        )

    def test_huge_name_and_reason_named_at_once_nothing_saved(self):
        status, _h, body = self.handover("N" * 301, reason="R" * 10001)
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("301", body)
        self.assertIn("300", body)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.tenure(), [("Renée Mansour432", "2027-01-01", "", "")])

    def test_far_future_effective_date_refused_named(self):
        status, _h, body = self.handover("Future432", effective="2099-01-01")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2099-01-01", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(len(self.tenure()), 1)
        self.assertEqual(self.tenure()[0][0], "Renée Mansour432")

    def test_identity_variants_of_current_manager_refused(self):
        variants = [
            "renée mansour432",
            "Renée\u200b Mansour432",
            unicodedata.normalize("NFD", "Renée Mansour432"),
        ]
        for variant in variants:
            status, _h, body = self.handover(variant)
            self.assertFalse(status.startswith("303"), (variant, status))
            self.assertIn("same", body.lower())
        self.assertEqual(len(self.tenure()), 1)

    def test_new_name_stored_canonical_and_limits_accepted(self):
        name = "Omar\u200b Haddad432"
        status, _h, body = self.handover(name, reason="R" * 10000)
        self.assertTrue(status.startswith("303"), (status, body))
        rows = self.tenure()
        self.assertEqual(rows[1][0], "Omar Haddad432")
        self.assertEqual(len(rows[1][3]), 10000)
        # A variant of the now-current manager is the same person.
        status, _h, _b = self.handover("OMAR HADDAD432", effective="2027-03-01")
        self.assertFalse(status.startswith("303"), status)
        self.assertEqual(len(self.tenure()), 2)

    def test_name_at_limit_and_date_within_a_year_accepted(self):
        status, _h, body = self.handover("M" * 300, effective="2028-01-16")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.tenure()[1][0], "M" * 300)


if __name__ == "__main__":
    unittest.main()
