"""Crane lift plan pre-lift checklist.

Hand calculation first (today 2027-01-11):
- LP-3194 load 18 t, chart capacity 24 t, threshold 75 ->
  75.00% of chart.
- Manager items C1..C4 all pending: live 4, done 0,
  not applicable 0, pending 4, done of applicable 0/4 = 0.00%.
  Approval refused naming the 4 pending items.
- C1 and C2 done, C3 not applicable with a reason: done 2,
  not applicable 1, pending 1, done of applicable 2/3 = 66.67%.
- C4 done: 3/3 = 100.00%, pending 0, approval succeeds.
- C5 added after approval and left pending: completion refused
  (the gate is rechecked at the final step). Withdraw C5,
  restore it, check it done: live 5, done 4, not applicable 1,
  pending 0, 100.00%; completion succeeds and checklist writes
  on the completed plan are refused.
- Duplicate item ID in another case, empty label, a check
  without who/date and not-applicable without a reason are
  refused by name and change no count.
- Correcting C1's label keeps old -> new on the screen.
- A withdrawn plan refuses checklist writes by name; restoring
  the plan lets the check through.
- Export: header + 2 rows (1 on LP-3195, 1 on LP-3196),
  formula cells escaped.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftChecklist3194Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Checklist Site3194",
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

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add_plan(self, plan_id: str = "LP-3194", operator: str = "Omar3194") -> int:
        self.post_ok(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": "1",
                "crane": "Mobile crane 3194",
                "load_description": "Precast beam",
                "load_weight": "18",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "24",
                "critical_threshold_percent": "75",
                "operator": operator,
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id=?", (plan_id,))[0][0]
        )

    def add_item(self, pk: int, item_id: str, label: str) -> None:
        self.post_ok(
            f"/lifts/{pk}",
            {"form": "checklist_add", "item_id": item_id, "label": label},
        )

    def item_pk(self, pk: int, item_id: str) -> int:
        return int(
            self.sql(
                "SELECT id FROM lift_checklist_items "
                "WHERE plan_pk=? AND item_id=? AND withdrawn=0",
                (pk, item_id),
            )[0][0]
        )

    def test_checklist_gates_approval_and_completion(self) -> None:
        pk = self.add_plan()
        for item_id, label in (
            ("C1", "Ground bearing checked"),
            ("C2", "Rigging inspected"),
            ("C3", "Signal person named"),
            ("C4", "=power line clearance confirmed"),
        ):
            self.add_item(pk, item_id, label)
        body = self.get_ok(f"/lifts/{pk}")
        self.assertIn("Checklist items: 4", body)
        self.assertIn("done: 0", body)
        self.assertIn("not applicable: 0", body)
        self.assertIn("pending: 4", body)
        self.assertIn("done of applicable: 0.00%", body)

        # Refusals by name, counts unchanged.
        body = self.post_ok(
            f"/lifts/{pk}",
            {"form": "checklist_add", "item_id": "c1", "label": "Again"},
        )
        self.assertIn("already recorded", body)
        body = self.post_ok(
            f"/lifts/{pk}",
            {"form": "checklist_add", "item_id": "C9", "label": ""},
        )
        self.assertIn("label is empty", body)
        body = self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_check",
                "item_pk": str(self.item_pk(pk, "C1")),
                "checked_by": "",
                "checked_date": "",
            },
        )
        self.assertIn("checked_by is empty", body)
        body = self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_na",
                "item_pk": str(self.item_pk(pk, "C3")),
                "reason": "",
                "actor": "Nadia3194",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("reason is empty", body)
        body = self.get_ok(f"/lifts/{pk}")
        self.assertIn("pending: 4", body)

        # Approval is refused while items are pending.
        body = self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "approve",
                "approved_by": "Lena3194",
                "approved_date": "2027-01-11",
            },
        )
        self.assertIn("4 checklist items are still pending", body)
        self.assertIn("status <b>planned</b>", self.get_ok(f"/lifts/{pk}"))

        # Correct C1's label; old -> new stays on the screen.
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_correct",
                "item_pk": str(self.item_pk(pk, "C1")),
                "label": "Ground bearing and mats checked",
                "reason": "Mats added",
                "actor": "Nadia3194",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{pk}")
        self.assertIn("Ground bearing checked -&gt;", body)
        self.assertIn("Ground bearing and mats checked", body)

        for item_id in ("C1", "C2"):
            self.post_ok(
                f"/lifts/{pk}",
                {
                    "form": "checklist_check",
                    "item_pk": str(self.item_pk(pk, item_id)),
                    "checked_by": "Nadia3194",
                    "checked_date": "2027-01-11",
                },
            )
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_na",
                "item_pk": str(self.item_pk(pk, "C3")),
                "reason": "Operator has full view of the load",
                "actor": "Nadia3194",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{pk}")
        self.assertIn("done: 2", body)
        self.assertIn("not applicable: 1", body)
        self.assertIn("pending: 1", body)
        self.assertIn("done of applicable: 66.67%", body)

        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_check",
                "item_pk": str(self.item_pk(pk, "C4")),
                "checked_by": "Nadia3194",
                "checked_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{pk}")
        self.assertIn("pending: 0", body)
        self.assertIn("done of applicable: 100.00%", body)
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "approve",
                "approved_by": "Lena3194",
                "approved_date": "2027-01-11",
            },
        )
        self.assertIn("status <b>approved</b>", self.get_ok(f"/lifts/{pk}"))

        # An item added after approval blocks completion until it
        # is dealt with; withdraw/restore keeps it recoverable.
        self.add_item(pk, "C5", "Tag lines rigged")
        body = self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Omar3194",
            },
        )
        self.assertIn("1 checklist item is still pending", body)
        c5 = str(self.item_pk(pk, "C5"))
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_withdraw",
                "item_pk": c5,
                "reason": "Added twice by mistake",
                "actor": "Nadia3194",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{pk}")
        self.assertIn("Checklist items: 4", body)
        self.assertIn("pending: 0", body)
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_restore",
                "item_pk": c5,
                "reason": "It was needed after all",
                "actor": "Nadia3194",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_check",
                "item_pk": c5,
                "checked_by": "Nadia3194",
                "checked_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{pk}")
        self.assertIn("Checklist items: 5", body)
        self.assertIn("done: 4", body)
        self.assertIn("not applicable: 1", body)
        self.assertIn("done of applicable: 100.00%", body)
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Omar3194",
            },
        )
        self.assertIn("status <b>completed</b>", self.get_ok(f"/lifts/{pk}"))
        body = self.post_ok(
            f"/lifts/{pk}",
            {"form": "checklist_add", "item_id": "C6", "label": "Late item"},
        )
        self.assertIn("completed", body)
        self.assertIn("Checklist items: 5", self.get_ok(f"/lifts/{pk}"))

    def test_withdrawn_plan_refuses_checklist_writes_and_export(self) -> None:
        pk = self.add_plan("LP-3195")
        self.add_item(pk, "C1", "Ground bearing checked")
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "withdraw",
                "reason": "Crane reassigned",
                "actor": "Nadia3194",
                "event_date": "2027-01-11",
            },
        )
        body = self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_check",
                "item_pk": str(self.item_pk(pk, "C1")),
                "checked_by": "Nadia3194",
                "checked_date": "2027-01-11",
            },
        )
        self.assertIn("withdrawn", body)
        self.assertIn("pending: 1", self.get_ok(f"/lifts/{pk}"))
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "restore",
                "reason": "Crane back on site",
                "actor": "Nadia3194",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "checklist_check",
                "item_pk": str(self.item_pk(pk, "C1")),
                "checked_by": "Nadia3194",
                "checked_date": "2027-01-11",
            },
        )
        self.assertIn("done of applicable: 100.00%", self.get_ok(f"/lifts/{pk}"))

        # Export carries the formula label escaped. A second
        # plan identical in every field would now be refused
        # as the same lift entered twice (wd13100), so this
        # one carries a different operator.
        pk2 = self.add_plan("LP-3196", operator="Omar3196")
        self.add_item(pk2, "C1", "=power line clearance confirmed")
        body = self.get_ok("/lifts-checklist.csv")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(rows[0][0], "plan_id")
        self.assertEqual(len(rows), 3)
        self.assertIn("'=power line clearance confirmed", body)


if __name__ == "__main__":
    unittest.main()
