"""Lift checklist label correction after a decision.

Worked figures first (today 2027-01-11):
- LP-2950 load 10 t / chart 20 t = 50.00%, threshold 75.
- C1 and C2 done, C3 not applicable: live 3, done 2,
  not applicable 1, pending 0, applicable 2, 100.00%.
- Correcting decided C1's check reopens it: done 1,
  not applicable 1, pending 1, applicable 2, 50.00%.
- Correcting decided C3's check reopens it too: done 1,
  not applicable 0, pending 2, applicable 3, 33.33%.
  Completion refuses naming the 2 pending items.
- Deciding both corrected checks again restores done 2,
  not applicable 1, pending 0, 100.00%, and completion succeeds.
- Resubmitting the recorded label refuses and writes no history.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftChecklistLabelWd2950Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Checklist Site2950",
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

    def item_pk(self, plan_pk: int, item_id: str) -> str:
        return str(
            self.sql(
                "SELECT id FROM lift_checklist_items "
                "WHERE plan_pk=? AND item_id=? AND withdrawn=0",
                (plan_pk, item_id),
            )[0][0]
        )

    def correct_label(self, plan_pk: int, item_id: str, label: str) -> str:
        return self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_correct",
                "item_pk": self.item_pk(plan_pk, item_id),
                "label": label,
                "reason": "The check itself changed",
                "actor": "Nadia2950",
                "event_date": "2027-01-11",
            },
        )

    def test_correcting_decided_check_reopens_it_before_completion(self) -> None:
        self.post_ok(
            "/lifts",
            {
                "plan_id": "LP-2950",
                "site_id": "1",
                "crane": "Mobile crane 2950",
                "load_description": "Precast beam",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar2950",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        plan_pk = int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id='LP-2950'")[0][0]
        )
        for item_id, label in (
            ("C1", "Ground bearing checked"),
            ("C2", "Rigging inspected"),
            ("C3", "Signal person named"),
        ):
            self.post_ok(
                f"/lifts/{plan_pk}",
                {"form": "checklist_add", "item_id": item_id, "label": label},
            )
        for item_id in ("C1", "C2"):
            self.post_ok(
                f"/lifts/{plan_pk}",
                {
                    "form": "checklist_check",
                    "item_pk": self.item_pk(plan_pk, item_id),
                    "checked_by": "Nadia2950",
                    "checked_date": "2027-01-11",
                },
            )
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_na",
                "item_pk": self.item_pk(plan_pk, "C3"),
                "reason": "Operator has full view of the load",
                "actor": "Nadia2950",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("Checklist items: 3", body)
        self.assertIn("done: 2", body)
        self.assertIn("not applicable: 1", body)
        self.assertIn("pending: 0", body)
        self.assertIn("done of applicable: 100.00%", body)
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "approve",
                "approved_by": "Lena2950",
                "approved_date": "2027-01-11",
            },
        )
        self.assertIn("status <b>approved</b>", self.get_ok(f"/lifts/{plan_pk}"))

        # The recorded label resubmitted is not a correction.
        body = self.correct_label(plan_pk, "C1", "Ground bearing checked")
        self.assertIn("already", body)
        self.assertEqual(
            self.sql(
                "SELECT correction_note FROM lift_checklist_items "
                "WHERE plan_pk=? AND item_id='C1'",
                (plan_pk,),
            ),
            [("",)],
        )

        self.correct_label(plan_pk, "C1", "Ground bearing and mats checked")
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("done: 1", body)
        self.assertIn("not applicable: 1", body)
        self.assertIn("pending: 1", body)
        self.assertIn("done of applicable: 50.00%", body)
        self.assertIn("Ground bearing checked -&gt;", body)
        self.assertEqual(
            self.sql(
                "SELECT status, checked_by, checked_date, na_reason "
                "FROM lift_checklist_items WHERE plan_pk=? AND item_id='C1'",
                (plan_pk,),
            ),
            [("pending", "", "", "")],
        )

        self.correct_label(plan_pk, "C3", "Signal person and radio check named")
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("done: 1", body)
        self.assertIn("not applicable: 0", body)
        self.assertIn("pending: 2", body)
        self.assertIn("done of applicable: 33.33%", body)
        self.assertEqual(
            self.sql(
                "SELECT status, checked_by, checked_date, na_reason "
                "FROM lift_checklist_items WHERE plan_pk=? AND item_id='C3'",
                (plan_pk,),
            ),
            [("pending", "", "", "")],
        )

        body = self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Omar2950",
            },
        )
        self.assertIn("2 checklist items are still pending", body)
        self.assertIn("status <b>approved</b>", self.get_ok(f"/lifts/{plan_pk}"))

        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_check",
                "item_pk": self.item_pk(plan_pk, "C1"),
                "checked_by": "Nadia2950",
                "checked_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_na",
                "item_pk": self.item_pk(plan_pk, "C3"),
                "reason": "Operator has full view and radio contact",
                "actor": "Nadia2950",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("done: 2", body)
        self.assertIn("not applicable: 1", body)
        self.assertIn("pending: 0", body)
        self.assertIn("done of applicable: 100.00%", body)
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Omar2950",
            },
        )
        self.assertIn("status <b>completed</b>", self.get_ok(f"/lifts/{plan_pk}"))


if __name__ == "__main__":
    unittest.main()
