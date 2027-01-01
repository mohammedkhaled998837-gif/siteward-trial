"""A corrective action cannot be due before the incident or
observation it answers, at entry or correction.

Hand calculation (today 2027-01-11): incident 2027-01-06,
observation 2027-01-07. Due 2027-01-05 linked to the incident and
due 2027-01-06 linked to the observation are refused, actions 0.
Due 2027-01-06 linked to the incident stands: open 1, overdue 1
(01-06 < 01-11). Correcting due to 2027-01-05 is refused, due
stays 2027-01-06; correcting to 2027-01-20 stands, overdue 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionDueBeforeLinkedTests(unittest.TestCase):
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
                "name": "Alpha0847G1",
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
            "INSERT INTO observations(id,site_id,observed_date,description)"
            " VALUES(1,1,'2027-01-07','OBS0847G1 guardrail gap')"
        )
        conn.execute(
            "INSERT INTO incidents(id,case_number,employee_name,site_id,"
            "incident_date,description,withdrawn,decided,recordable) VALUES"
            "(1,'C-0847G1','Worker0847G1',1,'2027-01-06','Fell0847G1',0,1,1)"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def dues(self) -> list[str]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT due_date FROM actions ORDER BY id").fetchall()
        conn.close()
        return [str(r[0]) for r in rows]

    def create(self, due: str, field: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix0847G1 guard",
                "site_id": "1",
                "owner": "Omar0847G1",
                "due_date": due,
                field: "1",
            },
        )
        return status, body

    def test_due_before_linked_record_refused_entry_and_correction(self) -> None:
        status, body = self.create("2027-01-05", "incident_id")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("2027-01-06", body)
        self.assertEqual(self.dues(), [])

        status, body = self.create("2027-01-06", "observation_id")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("2027-01-07", body)
        self.assertEqual(self.dues(), [])

        status, body = self.create("2027-01-06", "incident_id")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.dues(), ["2027-01-06"])
        _s, _h, overdue = self.c.request("GET", "/actions?view=overdue")
        self.assertIn("Fix0847G1 guard", overdue)

        status, _h, body = self.c.post(
            "/actions/1/edit",
            {
                "title": "Fix0847G1 guard",
                "owner": "Omar0847G1",
                "due_date": "2027-01-05",
                "site_id": "1",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("2027-01-06", body)
        self.assertEqual(self.dues(), ["2027-01-06"])

        status, _h, body = self.c.post(
            "/actions/1/edit",
            {
                "title": "Fix0847G1 guard",
                "owner": "Omar0847G1",
                "due_date": "2027-01-20",
                "site_id": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.dues(), ["2027-01-20"])
        _s, _h, overdue = self.c.request("GET", "/actions?view=overdue")
        self.assertNotIn("Fix0847G1 guard", overdue)


if __name__ == "__main__":
    unittest.main()
