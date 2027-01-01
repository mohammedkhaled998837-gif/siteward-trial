"""Lift approval/completion dated before a checklist decision.

Worked figures first (today 2027-01-11):
- LP-0856H3 load 10 t / chart 20 t = 50.00%, threshold 75.
- CH-A done 2027-01-10, CH-B not applicable 2027-01-11: live 2,
  done 1, not applicable 1, pending 0, applicable 1, 100.00%.
- Approval dated 2027-01-10 is before CH-B's decision, so it is
  refused naming CH-B; approval dated 2027-01-11 stands.
- LP-0856H3B: CH-A done 2027-01-09, approved 2027-01-10, then
  CH-C added and done 2027-01-11: live 2, done 2, pending 0.
- Completion dated 2027-01-10 (the approval day) is before
  CH-C's decision, so it is refused naming CH-C; completion
  dated 2027-01-11 stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftApproveBeforeChecklistWatchdog0856h3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0856H3",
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

    def get_ok(self, path: str) -> str:
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def plan(self, plan_id: str, operator: str) -> int:
        self.post_ok(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": "1",
                "crane": f"Mobile crane {plan_id}",
                "load_description": "Precast beam",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": operator,
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id=?", (plan_id,))[0][0]
        )

    def item_pk(self, plan_pk: int, item_id: str) -> str:
        return str(
            self.sql(
                "SELECT id FROM lift_checklist_items "
                "WHERE plan_pk=? AND item_id=? AND withdrawn=0",
                (plan_pk, item_id),
            )[0][0]
        )

    def add_done(self, plan_pk: int, item_id: str, label: str, day: str) -> None:
        self.post_ok(
            f"/lifts/{plan_pk}",
            {"form": "checklist_add", "item_id": item_id, "label": label},
        )
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_check",
                "item_pk": self.item_pk(plan_pk, item_id),
                "checked_by": "Nadia0856H3",
                "checked_date": day,
            },
        )

    def test_approval_and_completion_not_before_checklist_decision(self) -> None:
        pk = self.plan("LP-0856H3", "Omar0856H3")
        self.add_done(pk, "CH-A", "Ground bearing checked", "2027-01-10")
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_add",
                "item_id": "CH-B",
                "label": "Signal person named",
            },
        )
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_na",
                "item_pk": self.item_pk(pk, "CH-B"),
                "reason": "Operator has full view of the load",
                "actor": "Nadia0856H3",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{pk}")
        self.assertIn("50.00%", body)
        self.assertIn("Checklist items: 2", body)
        self.assertIn("done: 1", body)
        self.assertIn("not applicable: 1", body)
        self.assertIn("pending: 0", body)
        self.assertIn("done of applicable: 100.00%", body)

        body = self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "approve",
                "approved_by": "Lena0856H3",
                "approved_date": "2027-01-10",
            },
        )
        self.assertIn("CH-B", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(
            self.sql(
                "SELECT approved_by, approved_date FROM lift_plans WHERE id=?", (pk,)
            ),
            [("", "")],
        )
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "approve",
                "approved_by": "Lena0856H3",
                "approved_date": "2027-01-11",
            },
        )
        self.assertIn("status <b>approved</b>", self.get_ok(f"/lifts/{pk}"))

        pk2 = self.plan("LP-0856H3B", "Layla0856H3")
        self.add_done(pk2, "CH-A", "Ground bearing checked", "2027-01-09")
        self.post_ok(
            f"/lifts/{pk2}",
            {
                "form": "approve",
                "approved_by": "Lena0856H3",
                "approved_date": "2027-01-10",
            },
        )
        self.add_done(pk2, "CH-C", "Rigging inspected", "2027-01-11")
        body = self.get_ok(f"/lifts/{pk2}")
        self.assertIn("Checklist items: 2", body)
        self.assertIn("done: 2", body)
        self.assertIn("pending: 0", body)

        body = self.post_ok(
            f"/lifts/{pk2}",
            {
                "form": "complete",
                "completed_date": "2027-01-10",
                "actor": "Layla0856H3",
            },
        )
        self.assertIn("CH-C", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(
            self.sql("SELECT completed_date FROM lift_plans WHERE id=?", (pk2,)),
            [("",)],
        )
        self.post_ok(
            f"/lifts/{pk2}",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Layla0856H3",
            },
        )
        self.assertIn("status <b>completed</b>", self.get_ok(f"/lifts/{pk2}"))


if __name__ == "__main__":
    unittest.main()
