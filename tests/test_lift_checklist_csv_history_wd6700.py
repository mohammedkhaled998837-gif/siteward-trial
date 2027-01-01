"""Lift checklist CSV names correction and withdrawal history.

Worked figures first (today 2027-01-11):
- LP-6700 load 10 t / chart 20 t = 50.00%, threshold 75.
- C1 wording corrected, C2 withdrawn as a duplicate, C3 done:
  live 2, done 1, pending 1, done of applicable 50.00%.
- The checklist CSV has 3 item rows. C1's correction_note names
  the old wording, the new wording, the reason and Nadia6700.
  C2 reads withdrawn with its withdraw reason, actor and date.
  C3 reads done by Nadia6700 on 2027-01-11, history empty.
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


class LiftChecklistCsvHistoryWd6700Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Checklist Site6700",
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
                "SELECT id FROM lift_checklist_items WHERE plan_pk=? AND item_id=?",
                (plan_pk, item_id),
            )[0][0]
        )

    def test_checklist_csv_names_correction_and_withdrawal(self) -> None:
        self.post_ok(
            "/lifts",
            {
                "plan_id": "LP-6700",
                "site_id": "1",
                "crane": "Mobile crane 6700",
                "load_description": "Precast beam",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar6700",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        plan_pk = int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id='LP-6700'")[0][0]
        )
        for item_id, label in (
            ("C1", "Ground bearng checked6700"),
            ("C2", "Rigging inspected6700"),
            ("C3", "Signal person named6700"),
        ):
            self.post_ok(
                f"/lifts/{plan_pk}",
                {"form": "checklist_add", "item_id": item_id, "label": label},
            )
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_correct",
                "item_pk": self.item_pk(plan_pk, "C1"),
                "label": "Ground bearing checked6700",
                "reason": "Spelling6700",
                "actor": "Nadia6700",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_withdraw",
                "item_pk": self.item_pk(plan_pk, "C2"),
                "reason": "Duplicate6700",
                "actor": "Nadia6700",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_check",
                "item_pk": self.item_pk(plan_pk, "C3"),
                "checked_by": "Nadia6700",
                "checked_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/lifts/{plan_pk}")
        self.assertIn("Checklist items: 2", body)
        self.assertIn("done: 1", body)
        self.assertIn("pending: 1", body)
        self.assertIn("done of applicable: 50.00%", body)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/lifts-checklist.csv"))))
        self.assertEqual(len(rows), 3)
        by_item = {row["item_id"]: row for row in rows}
        self.assertEqual(by_item["C1"]["check"], "Ground bearing checked6700")
        self.assertEqual(by_item["C1"]["status"], "pending")
        self.assertIn("Ground bearng checked6700", by_item["C1"]["correction_note"])
        self.assertIn("Ground bearing checked6700", by_item["C1"]["correction_note"])
        self.assertIn("Spelling6700", by_item["C1"]["correction_note"])
        self.assertIn("Nadia6700", by_item["C1"]["correction_note"])
        self.assertEqual(by_item["C2"]["status"], "withdrawn")
        self.assertIn("Duplicate6700", by_item["C2"]["withdraw_reason"])
        self.assertIn("Nadia6700", by_item["C2"]["withdraw_reason"])
        self.assertIn("2027-01-11", by_item["C2"]["withdraw_reason"])
        self.assertEqual(by_item["C3"]["status"], "done")
        self.assertEqual(by_item["C3"]["checked_by"], "Nadia6700")
        self.assertEqual(by_item["C3"]["checked_date"], "2027-01-11")
        self.assertEqual(by_item["C3"]["correction_note"], "")
        self.assertEqual(by_item["C3"]["withdraw_reason"], "")


if __name__ == "__main__":
    unittest.main()
