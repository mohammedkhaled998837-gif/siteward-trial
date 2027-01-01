"""Correcting an observation date past its linked action's due date
is refused, so the action is never due before what it answers.

Hand calculation (today 2027-01-11): observation observed
2027-01-06, linked corrective action due 2027-01-09 stands (open 1,
overdue 1, due 2 days before today). Editing the observation date
to 2027-01-10 is refused naming the action and 2027-01-09, and the
observed date stays 2027-01-06. Editing it to 2027-01-09, equal to
the due date, stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationDateStrandsActionTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0855H2",
                "street_address": "1 River Rd",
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
        self.assertTrue(status.startswith("303"), (status, body))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO observations(id,site_id,observed_date,description,"
            "observer,location,severity) VALUES"
            "(1,1,'2027-01-06','OBS0855H2 guardrail gap','Mona0855H2',"
            "'Deck0855H2','high')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def observed(self) -> str:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT observed_date FROM observations WHERE id=1"
        ).fetchone()
        conn.close()
        return str(row[0])

    def edit(self, observed_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/observations/1/edit",
            {
                "description": "OBS0855H2 guardrail gap",
                "observer": "Mona0855H2",
                "location": "Deck0855H2",
                "severity": "high",
                "observed_date": observed_date,
            },
        )
        return status, body

    def test_observation_date_past_linked_action_due_refused(self) -> None:
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix0855H2 guard",
                "site_id": "1",
                "owner": "Omar0855H2",
                "due_date": "2027-01-09",
                "observation_id": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        _s, _h, overdue = self.c.request("GET", "/actions?view=overdue")
        self.assertIn("Fix0855H2 guard", overdue)

        status, body = self.edit("2027-01-10")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Fix0855H2 guard", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.observed(), "2027-01-06")

        status, body = self.edit("2027-01-09")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.observed(), "2027-01-09")


if __name__ == "__main__":
    unittest.main()
