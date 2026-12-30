"""Drill finding due before the drill itself (real-day).

Hand expectation (today 2027-01-11): drill held 2027-01-06.
A finding due 2026-01-20 (year typed one early) cannot be due
before the drill that found it: refused naming both dates,
nothing stored. Converting a finding with an action due
2026-01-20 is refused the same way, no action created.
A finding due on the drill date 2027-01-06 records, and
converting it due 2027-01-20 records exactly one action.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillFindingDueBeforeDrillReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Drill Due Site",
                "street_address": "4 Alarm Way",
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
                "drill_id": "DR-DUE",
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Mona",
                "scenario": "Workshop fire",
                "assembly_point": "Gate B",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.pk = int(self.sql("SELECT id FROM emergency_drills")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_due_before_drill_refused(self) -> None:
        _s, _h, body = self.c.post(
            f"/drills/{self.pk}",
            {
                "form": "finding",
                "finding": "Clear north stair",
                "owner": "Omar",
                "due_date": "2026-01-20",
            },
        )
        self.assertIn("2026-01-20", body)
        self.assertIn("2027-01-06", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM drill_findings"), [(0,)])
        self.c.post(
            f"/drills/{self.pk}",
            {
                "form": "finding",
                "finding": "Clear north stair",
                "owner": "Omar",
                "due_date": "2027-01-06",
            },
        )
        finding_id = int(self.sql("SELECT id FROM drill_findings")[0][0])
        _s, _h, body = self.c.post(
            f"/drills/{self.pk}",
            {
                "form": "convert",
                "finding_id": str(finding_id),
                "title": "Clear north stair",
                "owner": "Omar",
                "due_date": "2026-01-20",
            },
        )
        self.assertIn("2026-01-20", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        self.c.post(
            f"/drills/{self.pk}",
            {
                "form": "convert",
                "finding_id": str(finding_id),
                "title": "Clear north stair",
                "owner": "Omar",
                "due_date": "2027-01-20",
            },
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])


if __name__ == "__main__":
    unittest.main()
