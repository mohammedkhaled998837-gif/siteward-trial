"""Lift figures correction resubmitted with the recorded values.

Worked figures first (today 2027-01-11): plan LP-4200 load 10 t
on chart 20 t = 50.00% of chart, planned 2027-01-12, approved by
Dana4200 on 2027-01-10. Sending the correction form back with
the recorded figures (10.0 / 20.00 / 2027-01-12) changes nothing,
so it is refused by name, the approval stands and no correction
note is written. The real correction load 10 -> 12 t = 60.00% of
chart clears the approval and writes one history entry; sending
that same form again is refused, the history stays one entry.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

RECORDED = {
    "form": "correct",
    "load_weight": "10.0",
    "chart_capacity": "20.00",
    "planned_date": "2027-01-12",
    "reason": "figures checked",
    "actor": "Lead4200",
    "event_date": "2027-01-11",
}
CORRECTED = dict(RECORDED, load_weight="12", reason="load reweighed")


class LiftSameCorrectionWd4200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Yard4200",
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
        self.post(
            "/lifts",
            {
                "plan_id": "LP-4200",
                "site_id": "1",
                "crane": "TC-4200",
                "load_description": "Beam4200",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar4200",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana4200",
                "approved_date": "2027-01-10",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def row(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT load_weight, chart_capacity, planned_date, "
            "approved_by, approved_date, correction_note "
            "FROM lift_plans WHERE id=1"
        )[0]

    def test_same_correction_refused_approval_stands(self) -> None:
        # Recorded figures sent back: refused, approval stands.
        status, body = self.post("/lifts/1", RECORDED)
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("LP-4200", body)
        self.assertIn("already stands", body)
        self.assertEqual(
            self.row(), ("10", "20", "2027-01-12", "Dana4200", "2027-01-10", "")
        )
        # Blank load and no reason refused by name, nothing stored.
        for fields, needle in (
            (dict(CORRECTED, load_weight=""), "load_weight"),
            (dict(CORRECTED, reason=""), "reason"),
        ):
            _status, body = self.post("/lifts/1", fields)
            self.assertIn(needle, body)
            self.assertEqual(self.row()[3], "Dana4200")
        # The real correction: 12 / 20 = 60.00%, approval cleared.
        status, body = self.post("/lifts/1", CORRECTED)
        self.assertTrue(status.startswith("303"), (status, body))
        load, capacity, planned, approved_by, approved_date, note = self.row()
        # Capacity text stands as entered (20.00); the figure is 20.
        self.assertEqual((load, capacity, planned), ("12", "20.00", "2027-01-12"))
        self.assertEqual((approved_by, approved_date), ("", ""))
        self.assertEqual(note.count("load_weight"), 1)
        # The same form again: refused, history stays one entry.
        status, body = self.post("/lifts/1", CORRECTED)
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("already stands", body)
        self.assertEqual(self.row()[5].count("load_weight"), 1)


if __name__ == "__main__":
    unittest.main()
