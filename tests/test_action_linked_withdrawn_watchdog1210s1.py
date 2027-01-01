"""A new corrective action cannot answer a withdrawn observation
or injury case.

Hand calculation (today 2027-01-11, site Alpha1210S1 opened
2026-12-01): observation #1 observed 2027-01-07 and incident #1
case C-1210S1 dated 2027-01-06, both withdrawn. Creating an
action due 2027-01-20 linked to either is refused naming the
withdrawn source; actions stay 0. The prefilled form for the
withdrawn observation is refused too. Control: with both restored
(withdrawn=0), the same creation linked to the observation stands:
303, actions 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionLinkedWithdrawnTests(unittest.TestCase):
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
                "name": "Alpha1210S1",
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
            "withdrawn) VALUES(1,1,'2027-01-07','OBS1210S1 guardrail gap',1)"
        )
        conn.execute(
            "INSERT INTO incidents(id,case_number,employee_name,site_id,"
            "incident_date,description,withdrawn,decided,recordable) VALUES"
            "(1,'C-1210S1','Worker1210S1',1,'2027-01-06','Fell1210S1',1,1,1)"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def action_count(self) -> int:
        conn = sqlite3.connect(self.db)
        count = conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0]
        conn.close()
        return int(count)

    def create(self, field: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix1210S1 guard",
                "site_id": "1",
                "owner": "Omar1210S1",
                "due_date": "2027-01-20",
                field: "1",
            },
        )
        return status, body

    def test_action_on_withdrawn_source_refused(self) -> None:
        status, _h, body = self.c.request("GET", "/actions/new?observation_id=1")
        self.assertFalse(status.startswith("200"), (status, body))
        self.assertIn("withdrawn", body)

        status, body = self.create("observation_id")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Observation #1", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.action_count(), 0)

        status, body = self.create("incident_id")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Injury case #1", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.action_count(), 0)

        conn = sqlite3.connect(self.db)
        conn.execute("UPDATE observations SET withdrawn=0 WHERE id=1")
        conn.execute("UPDATE incidents SET withdrawn=0 WHERE id=1")
        conn.commit()
        conn.close()

        status, body = self.create("observation_id")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.action_count(), 1)


if __name__ == "__main__":
    unittest.main()
