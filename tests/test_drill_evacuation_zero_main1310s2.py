"""Drill evacuation time of zero seconds (main1310-site-2).

Hand numbers (today 2027-01-11): drill 2027-01-06 evacuation 240,
expected 42, accounted 40 stands (missing 2). The same drill with
evacuation 0 is refused by name and nothing is saved: 42 people
cannot evacuate in 0 seconds. Correcting 240 down to 0 is refused
the same way and 240 stays. Accounted 0 stays allowed: nobody
accounted is a real alarm, missing 42.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillEvacuationZeroTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Drill Zero Site",
                "street_address": "9 Dock Rd",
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

    def post_drill(
        self, drill_id: str, evacuation: str, accounted: str, scenario: str
    ) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Mona",
                "scenario": scenario,
                "assembly_point": "Gate B",
                "evacuation_seconds": evacuation,
                "expected_headcount": "42",
                "accounted_headcount": accounted,
                "cadence_days": "30",
                "notes": "",
            },
        )
        return status, str(body)

    def drills(self) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT drill_id, evacuation_seconds, expected_headcount,"
            " accounted_headcount FROM emergency_drills ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def test_zero_evacuation_refused_create_and_correct(self) -> None:
        status, body = self.post_drill("DR-13102A", "240", "40", "Workshop fire")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.post_drill("DR-13102B", "0", "40", "Yard fire")
        self.assertIn("evacuation_seconds is 0", body)
        self.assertFalse(status.startswith(("303", "500")), status)
        self.assertEqual(self.drills(), [("DR-13102A", 240, 42, 40)])
        status, _h, body = self.c.post(
            "/drills/1",
            {
                "form": "correct",
                "evacuation_seconds": "0",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "reason": "stopwatch misread",
                "actor": "Mona",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("evacuation_seconds is 0", str(body))
        self.assertFalse(status.startswith(("303", "500")), status)
        self.assertEqual(self.drills(), [("DR-13102A", 240, 42, 40)])
        status, body = self.post_drill("DR-13102C", "240", "0", "Night fire")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.drills(),
            [("DR-13102A", 240, 42, 40), ("DR-13102C", 240, 42, 0)],
        )


if __name__ == "__main__":
    unittest.main()
