"""Lift happened dates typed tomorrow are refused.

Hand expectation (today 2027-01-11, planned lift 2027-01-12):
a checklist check, an approval and a completion dated
2027-01-12 have not happened yet, so each is refused naming
2027-01-12 and today 2027-01-11 and nothing is saved (item
stays pending, plan stays planned, then approved not
completed). The same three steps dated 2027-01-11 record.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftFutureDatesReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Lift Site",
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
            "/lifts",
            {
                "plan_id": "LP-1",
                "site_id": "1",
                "crane": "Mobile crane",
                "load_description": "Precast beam",
                "load_weight": "18",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "24",
                "critical_threshold_percent": "75",
                "operator": "Omar",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM lift_plans")[0][0])
        self.post_ok(
            f"/lifts/{self.pk}",
            {"form": "checklist_add", "item_id": "C1", "label": "Rigging inspected"},
        )
        self.item = int(self.sql("SELECT id FROM lift_checklist_items")[0][0])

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

    def test_tomorrow_check_approval_completion_refused(self) -> None:
        body = self.post_ok(
            f"/lifts/{self.pk}",
            {
                "form": "checklist_check",
                "item_pk": str(self.item),
                "checked_by": "Nadia",
                "checked_date": "2027-01-12",
            },
        )
        self.assertIn("checked_date 2027-01-12 is after today (2027-01-11)", body)
        self.assertEqual(
            self.sql("SELECT status, checked_date FROM lift_checklist_items"),
            [("pending", "")],
        )
        self.post_ok(
            f"/lifts/{self.pk}",
            {
                "form": "checklist_check",
                "item_pk": str(self.item),
                "checked_by": "Nadia",
                "checked_date": "2027-01-11",
            },
        )

        body = self.post_ok(
            f"/lifts/{self.pk}",
            {
                "form": "approve",
                "approved_by": "Lena",
                "approved_date": "2027-01-12",
            },
        )
        self.assertIn("approved_date 2027-01-12 is after today (2027-01-11)", body)
        self.assertEqual(
            self.sql("SELECT approved_by, approved_date FROM lift_plans"),
            [("", "")],
        )
        self.post_ok(
            f"/lifts/{self.pk}",
            {
                "form": "approve",
                "approved_by": "Lena",
                "approved_date": "2027-01-11",
            },
        )

        body = self.post_ok(
            f"/lifts/{self.pk}",
            {
                "form": "complete",
                "completed_date": "2027-01-12",
                "actor": "Dina",
            },
        )
        self.assertIn("completed_date 2027-01-12 is after today (2027-01-11)", body)
        self.assertEqual(
            self.sql("SELECT completed_date, completed_by FROM lift_plans"),
            [("", "")],
        )
        self.post_ok(
            f"/lifts/{self.pk}",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Dina",
            },
        )
        self.assertEqual(
            self.sql("SELECT completed_date FROM lift_plans"), [("2027-01-11",)]
        )
