"""Incident detail counted days match the log K/L counts.

Hand expectation (today 2027-01-11; the 180 cap applies to the
K+L combination, K only for (H), L only for (H)/(I)):
- H entered days_away=100, restriction_days=100: counted
  100 and 80 (100+80=180), entered 100 named beside restriction.
- H entered 10 and 5: counted 10 and 5, no entered note.
- I entered 0 and 200: counted 0 and 180, entered 200 named.
- G entered 30 and 20: counted 0 and 0, entered values named.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentDetailCountedDaysTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha12107",
                "street_address": "3 Ladder Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def detail(self, outcome: str, away: int, restricted: int) -> str:
        conn = sqlite3.connect(self.db)
        cur = conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number, recordable, outcome, death,"
            " days_away, restricted, restriction_days)"
            " VALUES(?,?,?,?,?,1,?,?,?,?,?)",
            (
                "Worker12107",
                1,
                "2027-01-06",
                "Fell from ladder12107",
                f"C-12107{outcome}{away}",
                outcome,
                1 if outcome == "G" else 0,
                away,
                1 if restricted else 0,
                restricted,
            ),
        )
        pk = cur.lastrowid
        conn.commit()
        conn.close()
        status, _h, body = self.c.request("GET", f"/incidents/{pk}")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_detail_counted_days_match_log_counts(self) -> None:
        page = self.detail("H", 100, 100)
        self.assertIn("Days away (counted)</th><td>100", page)
        self.assertIn("Restriction days (counted)</th><td>80", page)
        self.assertIn("(entered 100", page)

        page = self.detail("H", 10, 5)
        self.assertIn("Days away (counted)</th><td>10", page)
        self.assertIn("Restriction days (counted)</th><td>5", page)
        self.assertNotIn("(entered 10", page)
        self.assertNotIn("(entered 5", page)

        page = self.detail("I", 0, 200)
        self.assertIn("Days away (counted)</th><td>0", page)
        self.assertIn("Restriction days (counted)</th><td>180", page)
        self.assertIn("(entered 200", page)

        page = self.detail("G", 30, 20)
        self.assertIn("Days away (counted)</th><td>0", page)
        self.assertIn("Restriction days (counted)</th><td>0", page)
        self.assertIn("(entered 30", page)
        self.assertIn("(entered 20", page)
