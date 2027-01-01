"""Closing a site before a standing lift completion is refused.

Hand calculation first (today 2027-01-11): Alpha1115S4 opened
2026-12-01. Plan LP-1115S4 load 10 t on chart 20 t = 50.00% of
chart, planned 2027-01-07, checklist item decided 2027-01-07,
approved 2027-01-07, completed 2027-01-09 while the site is open:
completed plans 1. Closing Alpha1115S4 on 2027-01-08 would strand
the 2027-01-09 completion after closure, so it is refused naming
"lift completion 2027-01-09"; the site stays open and the
completion stands. Beta1115S4's plan is withdrawn before approval
with no completion, so closing it on 2027-01-08 stands. Closing
Alpha1115S4 on the completion day 2027-01-09 stands.
Gamma1115S4 closed 2027-01-08 with an approved plan: completing
it dated 2027-01-09 is refused naming the closed site and stores
nothing, completed_date stays ''.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteCloseLiftCompletionMain1115S4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1115S4", "Beta1115S4", "Gamma1115S4"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def plan(self, plan_id: str, site_id: str, operator: str) -> int:
        self.post_ok(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": site_id,
                "crane": f"Mobile crane {plan_id}",
                "load_description": "Precast beam1115S4",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate1115S4",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": operator,
                "planned_date": "2027-01-07",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id=?", (plan_id,))[0][0]
        )

    def decide_and_approve(self, pk: int) -> None:
        self.post_ok(
            f"/lifts/{pk}",
            {"form": "checklist_add", "item_id": "CH-A", "label": "Ground1115S4"},
        )
        item_pk = self.sql(
            "SELECT id FROM lift_checklist_items WHERE plan_pk=?", (pk,)
        )[0][0]
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_check",
                "item_pk": str(item_pk),
                "checked_by": "Nadia1115S4",
                "checked_date": "2027-01-07",
            },
        )
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "approve",
                "approved_by": "Lena1115S4",
                "approved_date": "2027-01-07",
            },
        )

    def test_close_before_standing_completion_refused(self) -> None:
        pk = self.plan("LP-1115S4", "1", "Omar1115S4")
        self.decide_and_approve(pk)
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "complete",
                "completed_date": "2027-01-09",
                "actor": "Omar1115S4",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM lift_plans "
                "WHERE withdrawn=0 AND completed_date<>''"
            ),
            [(1,)],
        )

        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1115S4"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("lift completion 2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        self.assertEqual(
            self.sql("SELECT completed_date FROM lift_plans WHERE id=?", (pk,)),
            [("2027-01-09",)],
        )

        # A withdrawn plan with no completion does not block closure.
        pk2 = self.plan("LP-1115S4B", "2", "Layla1115S4")
        self.post_ok(
            f"/lifts/{pk2}",
            {
                "form": "withdraw",
                "reason": "lift cancelled1115S4",
                "actor": "Lead1115S4",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1115S4"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=2"),
            [("2027-01-08",)],
        )

        # Closing on the completion day itself stands.
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-09", "closure_reason": "work finished1115S4"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-09",)],
        )

        # Completing a lift dated after closure is refused too.
        pk3 = self.plan("LP-1115S4G", "3", "Karim1115S4")
        self.decide_and_approve(pk3)
        self.post_ok(
            "/sites/3/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1115S4"},
        )
        status, _h, body = self.c.post(
            f"/lifts/{pk3}",
            {
                "form": "complete",
                "completed_date": "2027-01-09",
                "actor": "Karim1115S4",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Gamma1115S4 is closed (2027-01-08)", body)
        self.assertEqual(
            self.sql("SELECT completed_date FROM lift_plans WHERE id=?", (pk3,)),
            [("",)],
        )


if __name__ == "__main__":
    unittest.main()
