"""Drill cadence written digits (reader round 16).

Hand expectation: cadence is whole days of at least 1.
- 5000 zeros before 30 is the number 30: drill 2027-01-06
  records with cadence_days 30, next due 2027-02-05.
- Arabic-Indic zero is zero: refused by name, nothing saved.
- Superscript two is not a decimal number: refused by name,
  nothing saved (not a 500 page).
- 5000 nines puts next due past any date: refused by name.
- Counts likewise: 5000 zeros before expected 42 is 42;
  superscript accounted is refused by name, nothing saved.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillCadenceWrittenTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Drill Cadence Site",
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
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_drill(
        self,
        drill_id: str,
        cadence: str,
        expected: str = "42",
        accounted: str = "40",
        scenario: str = "Workshop fire",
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
                "evacuation_seconds": "240",
                "expected_headcount": expected,
                "accounted_headcount": accounted,
                "cadence_days": cadence,
                "notes": "",
            },
        )
        return status, str(body)

    def cadences(self) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT drill_id, cadence_days FROM emergency_drills ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def test_written_cadence_read_or_refused_by_name(self) -> None:
        status, body = self.post_drill("DR-PAD", "0" * 5000 + "30")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        for drill_id, cadence in (("DR-ZERO", "٠"), ("DR-SUPER", "²")):
            status, body = self.post_drill(drill_id, cadence)
            self.assertIn("not a whole number of days of at least 1", body)
            self.assertFalse(status.startswith("500"), status)
        status, body = self.post_drill("DR-HUGE", "9" * 5000)
        self.assertIn("past any date that can be shown", body)
        self.assertFalse(status.startswith("500"), status)
        status, body = self.post_drill(
            "DR-COUNT-PAD", "30", expected="0" * 5000 + "42", scenario="Yard fire"
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.post_drill("DR-COUNT-SUPER", "30", accounted="²")
        self.assertIn("accounted_headcount", body)
        self.assertIn("is not a whole number", body)
        self.assertFalse(status.startswith("500"), status)
        self.assertEqual(self.cadences(), [("DR-PAD", 30), ("DR-COUNT-PAD", 30)])


if __name__ == "__main__":
    unittest.main()
