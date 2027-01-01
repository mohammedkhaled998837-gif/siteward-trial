"""Lift approval dated after its site closed is refused.

Hand calculation first (today 2027-01-11): Alpha1050S31 opened
2026-12-01. LP-1050S31 load 10 t on chart 20 t = 50.00% of
chart, planned 2027-01-07, checklist C1 done 2027-01-06: live
1, done 1, pending 0, 100.00%. Approving by Mona1050S31 dated
2027-01-09 while the site is open stands. Closing
Alpha1050S31 on 2027-01-08 is refused naming the stranded lift
approval 2027-01-09, closed_date ''. Withdrawing the plan,
closing on 2027-01-08 then stands; restoring is refused
naming Alpha1050S31 and 2027-01-08, plan stays withdrawn.
Beta1050S31 opened 2026-12-01, LP-1050S31-B planned
2027-01-07, checklist done 2027-01-06; closing Beta1050S31 on
2027-01-08 stands. Approving dated 2027-01-09 is refused
naming Beta1050S31 and 2027-01-08, plan stays planned with no
approver; approving dated 2027-01-08, the closure day itself,
stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftApprovalSiteLifeWatchdog1050s31Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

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

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def make_site(self, name: str) -> None:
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

    def make_plan(self, plan_id: str, site_id: str, pk: str) -> None:
        self.post_ok(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": site_id,
                "crane": "Mobile1050S31",
                "load_description": "Precast1050S31",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar1050S31",
                "planned_date": "2027-01-07",
                "notes": "",
            },
        )
        self.post_ok(
            f"/lifts/{pk}",
            {"form": "checklist_add", "item_id": "C1", "label": "Ground1050S31"},
        )
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_check",
                "item_pk": pk,
                "checked_by": "Mona1050S31",
                "checked_date": "2027-01-06",
            },
        )

    def plan(self, pk: str) -> tuple[Any, ...]:
        return self.sql(
            "SELECT approved_by, approved_date, withdrawn FROM "
            f"lift_plans WHERE id={pk}"
        )[0]

    def test_approval_after_closure_refused(self) -> None:
        self.make_site("Alpha1050S31")
        self.make_plan("LP-1050S31", "1", "1")
        self.assertEqual(self.plan("1"), ("", "", 0))

        status, _body = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Mona1050S31",
                "approved_date": "2027-01-09",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.plan("1"), ("Mona1050S31", "2027-01-09", 0))

        status, body = self.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S31"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("lift approval 2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])

        status, _body = self.post(
            "/lifts/1",
            {
                "form": "withdraw",
                "reason": "duplicate sheet1050S31",
                "actor": "Mona1050S31",
                "event_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.plan("1"), ("Mona1050S31", "2027-01-09", 1))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S31"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-08",)],
        )

        status, body = self.post(
            "/lifts/1",
            {
                "form": "restore",
                "reason": "sheet was right1050S31",
                "actor": "Mona1050S31",
                "event_date": "2027-01-10",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1050S31", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.plan("1"), ("Mona1050S31", "2027-01-09", 1))

        self.make_site("Beta1050S31")
        self.make_plan("LP-1050S31-B", "2", "2")
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S31"},
        )

        status, body = self.post(
            "/lifts/2",
            {
                "form": "approve",
                "approved_by": "Mona1050S31",
                "approved_date": "2027-01-09",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Beta1050S31", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.plan("2"), ("", "", 0))

        status, _body = self.post(
            "/lifts/2",
            {
                "form": "approve",
                "approved_by": "Mona1050S31",
                "approved_date": "2027-01-08",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.plan("2"), ("Mona1050S31", "2027-01-08", 0))


if __name__ == "__main__":
    unittest.main()
