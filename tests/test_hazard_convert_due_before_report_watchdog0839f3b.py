"""Converting a hazard report to an action due before the report.

Hand expectation first (today 2027-01-11): site Alpha0839F3B
opened 2026-12-01, report HZ-0839F3B reported 2027-01-06.
Converting with due_date 2027-01-05 puts the corrective action
due one day before the report existed: refused naming both
dates, no action recorded, report stays unconverted. Due on the
report day itself, 2027-01-06, stands: one action. A second
report converted due 2027-01-20 stands: two actions.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HazardConvertDueBeforeReportTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 11)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0839F3B",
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
        for report_id in ("HZ-0839F3B", "HZ-0839F3C"):
            status, _h, body = self.c.post(
                "/hazards",
                {
                    "report_id": report_id,
                    "kind": "hazard",
                    "site_id": "1",
                    "reported_date": "2027-01-06",
                    "reporter": "Dana0839F3B",
                    "location": "Bay 3",
                    "description": f"Guard rail missing {report_id}",
                    "immediate_action": "Area cordoned",
                },
            )
            self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_due_before_report_refused_report_day_stands(self) -> None:
        status, _h, body = self.c.post(
            "/hazards/1/convert",
            {
                "title": "Fit guard rail",
                "owner": "Sam0839F3B",
                "due_date": "2027-01-05",
            },
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-06", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        self.assertEqual(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=1"),
            [(None,)],
        )
        status, _h, body = self.c.post(
            "/hazards/1/convert",
            {
                "title": "Fit guard rail",
                "owner": "Sam0839F3B",
                "due_date": "2027-01-06",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/hazards/2/convert",
            {
                "title": "Fit second rail",
                "owner": "Sam0839F3B",
                "due_date": "2027-01-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT due_date FROM actions ORDER BY id"),
            [("2027-01-06",), ("2027-01-20",)],
        )
