"""Lift checklist item withdraw and restore stay in history.

Hand calculation first (today 2027-01-11): LP-9900 load 10 t on
chart 20 t = 50.00%. Items C1 pending, C2 pending, C3 done:
live 3, done 1, pending 2, done of applicable 33.33%.
Withdrawing C2 (entered twice9900, Mona9900) leaves live 2,
done 1, pending 1, 50.00%. Restoring it (rigging confirmed9900,
Omar9900) returns live 3, pending 2, 33.33% once, and both
events stay named on the screen and in the CSV correction note.
Withdrawing C2 again (wrong plan9900, Layla9900) names all
three events and the standing withdraw reason.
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


class LiftChecklistWithdrawHistoryWd9900Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Checklist Site9900",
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

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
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
                f"WHERE plan_pk={plan_pk} AND item_id='{item_id}'"
            )[0][0]
        )

    def csv_item(self, item_id: str) -> dict[str, str]:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/lifts-checklist.csv"))))
        return next(row for row in rows if row["item_id"] == item_id)

    def test_withdraw_restore_history_kept(self) -> None:
        self.post_ok(
            "/lifts",
            {
                "plan_id": "LP-9900",
                "site_id": "1",
                "crane": "Mobile crane 9900",
                "load_description": "Precast beam",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar9900",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        plan_pk = int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id='LP-9900'")[0][0]
        )
        for item_id, label in (
            ("C1", "Ground bearing checked9900"),
            ("C2", "Rigging inspected9900"),
            ("C3", "Signal person named9900"),
        ):
            self.post_ok(
                f"/lifts/{plan_pk}",
                {"form": "checklist_add", "item_id": item_id, "label": label},
            )
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_check",
                "item_pk": self.item_pk(plan_pk, "C3"),
                "checked_by": "Nadia9900",
                "checked_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("Checklist items: 3", body)
        self.assertIn("done: 1", body)
        self.assertIn("pending: 2", body)
        self.assertIn("done of applicable: 33.33%", body)

        c2 = self.item_pk(plan_pk, "C2")
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_withdraw",
                "item_pk": c2,
                "reason": "entered twice9900",
                "actor": "Mona9900",
                "event_date": "2027-01-10",
            },
        )
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("Checklist items: 2", body)
        self.assertIn("pending: 1", body)
        self.assertIn("done of applicable: 50.00%", body)
        self.assertIn("entered twice9900", body)

        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_restore",
                "item_pk": c2,
                "reason": "rigging confirmed9900",
                "actor": "Omar9900",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("Checklist items: 3", body)
        self.assertIn("pending: 2", body)
        self.assertIn("done of applicable: 33.33%", body)
        self.assertIn("entered twice9900", body)
        self.assertIn("Mona9900", body)
        self.assertIn("rigging confirmed9900", body)
        row = self.csv_item("C2")
        self.assertEqual(row["status"], "pending")
        self.assertIn("entered twice9900", row["correction_note"])
        self.assertIn("Mona9900", row["correction_note"])
        self.assertIn("rigging confirmed9900", row["correction_note"])
        self.assertIn("Omar9900", row["correction_note"])

        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_withdraw",
                "item_pk": c2,
                "reason": "wrong plan9900",
                "actor": "Layla9900",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("Checklist items: 2", body)
        for needle in (
            "entered twice9900",
            "rigging confirmed9900",
            "wrong plan9900",
        ):
            self.assertIn(needle, body)
        row = self.csv_item("C2")
        self.assertEqual(row["status"], "withdrawn")
        self.assertIn("wrong plan9900", row["withdraw_reason"])
        for needle in (
            "entered twice9900",
            "rigging confirmed9900",
            "wrong plan9900",
        ):
            self.assertIn(needle, row["correction_note"])


if __name__ == "__main__":
    unittest.main()
