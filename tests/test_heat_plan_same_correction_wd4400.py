"""Heat-plan correction resubmitted with recorded values is refused.

Hand calculation first (today 2027-01-11):
- HP-4400 checked 2027-01-10, day shift, checked by
  Dana4400, water not_ready and shade/rest/emergency
  ready: status gaps: water, correction history empty.
- Resubmitting the correction form with every recorded
  value unchanged must be refused by name and write no
  correction note; status stays gaps: water.
- A real correction, water not_ready -> ready with a
  reason: status all-ready, one correction note naming
  the change. Resubmitting that same form again is
  refused the same way and the note still stands once.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatPlanSameCorrectionWd4400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Plan Site4400",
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
        self.post_ok(
            "/heat-plan",
            {
                "check_id": "HP-4400",
                "site_id": "1",
                "check_date": "2027-01-10",
                "shift": "day4400",
                "checked_by": "Dana4400",
                "water_status": "not_ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "Refill bowser4400",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM heat_plan_checks WHERE check_id='HP-4400'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "check_date": "2027-01-10",
            "shift": "day4400",
            "checked_by": "Dana4400",
            "water_status": "not_ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "Refill bowser4400",
            "notes": "",
            "reason": "bowser refilled4400",
            "actor": "Lead4400",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/heat-plan/{self.pk}", fields)
        return status, str(body)

    def note(self) -> str:
        return str(self.sql("SELECT correction_note FROM heat_plan_checks")[0][0] or "")

    def test_same_correction_refused_history_stands(self) -> None:
        status, body = self.correct()
        self.assertIn("Nothing was saved", body)
        self.assertIn("HP-4400", body)
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.note(), "")

        status, body = self.correct(water_status="ready")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        note = self.note()
        self.assertIn("water_status not_ready -> ready", note)
        self.assertEqual(note.count("bowser refilled4400"), 1)
        status, _h, body = self.c.request("GET", f"/heat-plan/{self.pk}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("all-ready", str(body))

        status, body = self.correct(water_status="ready")
        self.assertIn("Nothing was saved", body)
        self.assertIn("HP-4400", body)
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.note(), note)
        self.assertNotIn("no field changed", self.note())
