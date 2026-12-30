"""Emergency drill dated after today is refused by name.

Hand expectation first (today 2027-01-11, month closing): a
fire drill dated 2027-01-12 -- tomorrow, the usual one-day
typo -- with expected 42, accounted 40 (missing 2), evacuation
180 seconds and a 90-day cadence records a muster nobody has
held yet and pushes the next drill due to 2027-04-12, hiding
that a drill is due now. It must be refused naming drill_date
and today, nothing saved. The same drill dated today,
2027-01-11, is accepted: missing 42 - 40 = 2, next due
2027-01-11 + 90 days = 2027-04-11.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FORM = {
    "drill_id": "DRILL-2027-01",
    "site_id": "1",
    "kind": "fire",
    "conducted_by": "Dana Safety",
    "scenario": "Warehouse fire",
    "assembly_point": "North gate",
    "evacuation_seconds": "180",
    "expected_headcount": "42",
    "accounted_headcount": "40",
    "cadence_days": "90",
    "notes": "",
}


class DrillFutureDateReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Drill Site Reader2",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_tomorrow_drill_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post("/drills", dict(FORM, drill_date="2027-01-12"))
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("drill_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM emergency_drills")[0][0], 0)

        status, _h, body = self.c.post("/drills", dict(FORM, drill_date="2027-01-11"))
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT drill_date, expected_headcount, "
                "accounted_headcount, cadence_days FROM emergency_drills"
            ),
            [("2027-01-11", 42, 40, 90)],
        )
        status, _h, body = self.c.request("GET", "/drills")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("missing 2", body)
        self.assertIn("2027-04-11", body)


if __name__ == "__main__":
    unittest.main()
