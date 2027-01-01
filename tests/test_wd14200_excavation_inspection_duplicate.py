"""Identical standing excavation inspection resubmitted.

Hand calculation first (today 2027-01-11):
- EX-14200 opened 2027-01-09, depth 6.5 ft, shoring.
  Inspection 2027-01-11 by Mona14200, safe_to_enter,
  precautions "shores checked14200", notes "morning14200":
  standing inspections 1, not inspected today 0.
- Resubmitting the identical inspection (competent person
  typed " mona14200 ") is refused naming the standing
  inspection; standing inspections stay 1.
- A different inspection the same day by Omar14200 is
  accepted: standing inspections 2.
- After withdrawing the first inspection, re-recording the
  identical inspection is accepted because a withdrawn
  inspection does not block: standing 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Wd14200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Trench Site14200",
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
            "/excavations",
            {
                "excavation_id": "EX-14200",
                "site_id": "1",
                "location": "North trench14200",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-09",
                "notes": "",
            },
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

    def inspect(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "inspect",
            "inspected_date": "2027-01-11",
            "competent_person": "Mona14200",
            "result": "safe_to_enter",
            "findings": "",
            "precautions": "shores checked14200",
            "notes": "morning14200",
        }
        fields.update(over)
        status, _h, body = self.c.post("/excavations/1", fields)
        return str(status), str(body)

    def standing(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM excavation_inspections "
                "WHERE excavation_pk=1 AND withdrawn=0"
            )[0][0]
        )

    def test_identical_standing_inspection_refused(self) -> None:
        status, _body = self.inspect()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 1)

        status, body = self.inspect(competent_person=" mona14200 ")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("EX-14200", body)
        self.assertIn("already", body)
        self.assertEqual(self.standing(), 1)

        status, _body = self.inspect(competent_person="Omar14200")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 2)

        first = self.sql(
            "SELECT MIN(id) FROM excavation_inspections WHERE excavation_pk=1"
        )[0][0]
        self.post_ok(
            "/excavations/1",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(first),
                "reason": "entered twice14200",
                "actor": "Mona14200",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.standing(), 1)

        status, _body = self.inspect()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 2)
        withdrawn = self.sql(
            "SELECT COUNT(*) FROM excavation_inspections "
            "WHERE excavation_pk=1 AND withdrawn=1"
        )[0][0]
        self.assertEqual(withdrawn, 1)
