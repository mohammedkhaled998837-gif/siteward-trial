"""Lift checklist decision dated after its site closed is refused.

Hand calculation first (today 2027-01-11): Alpha1050S22 opened
2026-12-01. LP-1050S22 load 10 t on chart 20 t = 50.00% of
chart, planned 2027-01-07. Items C1/C2: live 2, done 0,
pending 2. C1 done 2027-01-09 stands while the site is open:
done 1, pending 1, 50.00%. Closing Alpha1050S22 on 2027-01-08
is refused naming the stranded lift checklist check
2027-01-09, closed_date ''. Withdraw C1: live 1, done 0,
pending 1; closing on 2027-01-08 then stands. Restoring C1 is
refused naming Alpha1050S22 and 2027-01-08, C1 stays
withdrawn. Marking C2 done or not applicable dated 2027-01-09
is refused the same way, C2 stays pending. Marking C2 done
2027-01-08, the closure day itself, stands: live 1, done 1,
pending 0, 100.00%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftChecklistSiteLifeWatchdog1050s22Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S22",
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
                "plan_id": "LP-1050S22",
                "site_id": "1",
                "crane": "Mobile1050S22",
                "load_description": "Precast1050S22",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar1050S22",
                "planned_date": "2027-01-07",
                "notes": "",
            },
        )
        for item_id, label in (
            ("C1", "Ground bearing1050S22"),
            ("C2", "Rigging1050S22"),
        ):
            self.post_ok(
                "/lifts/1",
                {"form": "checklist_add", "item_id": item_id, "label": label},
            )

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

    def item(self, item_id: str) -> tuple[Any, ...]:
        return self.sql(
            "SELECT status, checked_date, withdrawn FROM "
            f"lift_checklist_items WHERE item_id='{item_id}'"
        )[0]

    def test_decision_after_closure_refused(self) -> None:
        self.assertEqual(self.item("C1"), ("pending", "", 0))
        status, _body = self.post(
            "/lifts/1",
            {
                "form": "checklist_check",
                "item_pk": "1",
                "checked_by": "Mona1050S22",
                "checked_date": "2027-01-09",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.item("C1"), ("done", "2027-01-09", 0))

        status, body = self.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S22"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("lift checklist check 2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])

        status, _body = self.post(
            "/lifts/1",
            {
                "form": "checklist_withdraw",
                "item_pk": "1",
                "reason": "duplicate sheet1050S22",
                "actor": "Mona1050S22",
                "event_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.item("C1"), ("done", "2027-01-09", 1))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S22"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-08",)],
        )

        status, body = self.post(
            "/lifts/1",
            {
                "form": "checklist_restore",
                "item_pk": "1",
                "reason": "sheet was right1050S22",
                "actor": "Mona1050S22",
                "event_date": "2027-01-10",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1050S22", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.item("C1"), ("done", "2027-01-09", 1))

        status, body = self.post(
            "/lifts/1",
            {
                "form": "checklist_check",
                "item_pk": "2",
                "checked_by": "Mona1050S22",
                "checked_date": "2027-01-09",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1050S22", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.item("C2"), ("pending", "", 0))

        status, body = self.post(
            "/lifts/1",
            {
                "form": "checklist_na",
                "item_pk": "2",
                "reason": "no rigging1050S22",
                "actor": "Mona1050S22",
                "event_date": "2027-01-09",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1050S22", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.item("C2"), ("pending", "", 0))

        status, _body = self.post(
            "/lifts/1",
            {
                "form": "checklist_check",
                "item_pk": "2",
                "checked_by": "Mona1050S22",
                "checked_date": "2027-01-08",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.item("C2"), ("done", "2027-01-08", 0))
        status, _h, body = self.c.request("GET", "/lifts/1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Checklist items: 1", body)
        self.assertIn("done: 1", body)
        self.assertIn("pending: 0", body)
        self.assertIn("done of applicable: 100.00%", body)


if __name__ == "__main__":
    unittest.main()
