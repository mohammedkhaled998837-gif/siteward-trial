"""Mistyped drill date corrected from the drill screen (main1855-site-3).

Hand numbers (today 2027-01-11): site opened 2026-12-01, drill
typed 2027-01-10, cadence 30, next due 2027-02-09; really held
2027-01-06, next due 2027-02-05. A finding due 2027-01-08 refuses
against the typed date, stands after the correction. Correcting
later than that finding, before the site opened, after today, or
blank is refused by name and the recorded date stays.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillDateCorrectionTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Drill Date Site",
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
        status, _h, body = self.c.post(
            "/drills",
            {
                "drill_id": "DR-1855S3",
                "site_id": "1",
                "drill_date": "2027-01-10",
                "kind": "fire",
                "conducted_by": "Mona",
                "scenario": "Workshop fire",
                "assembly_point": "Gate B",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "cadence_days": "30",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def drill_date(self) -> object:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT drill_date FROM emergency_drills WHERE id=1"
        ).fetchone()
        conn.close()
        return row[0]

    def correct(self, drill_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/drills/1",
            {
                "form": "correct",
                "drill_date": drill_date,
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "reason": "date typed from the wrong sheet",
                "actor": "Mona",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_mistyped_drill_date_corrected(self) -> None:
        status, _h, body = self.c.post(
            "/drills/1",
            {
                "form": "finding",
                "finding": "Blocked exit",
                "owner": "Omar",
                "due_date": "2027-01-08",
            },
        )
        self.assertIn("before the drill date 2027-01-10", str(body))
        self.assertFalse(status.startswith(("303", "500")), status)

        status, body = self.correct("2027-01-06")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.drill_date(), "2027-01-06")
        status, _h, body = self.c.request("GET", "/drills/1")
        self.assertIn("next drill due 2027-02-05", str(body))
        self.assertIn("drill date 2027-01-10 to 2027-01-06", str(body))

        status, _h, body = self.c.post(
            "/drills/1",
            {
                "form": "finding",
                "finding": "Blocked exit",
                "owner": "Omar",
                "due_date": "2027-01-08",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        status, body = self.correct("2027-01-09")
        self.assertIn("2027-01-08", body)
        self.assertFalse(status.startswith(("303", "500")), status)
        self.assertEqual(self.drill_date(), "2027-01-06")

        status, body = self.correct("2026-11-30")
        self.assertIn("opened 2026-12-01", body)
        self.assertEqual(self.drill_date(), "2027-01-06")

        status, body = self.correct("2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.drill_date(), "2027-01-06")

        status, body = self.correct("")
        self.assertIn("drill_date", body)
        self.assertEqual(self.drill_date(), "2027-01-06")


if __name__ == "__main__":
    unittest.main()
