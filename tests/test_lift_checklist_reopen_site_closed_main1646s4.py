"""Lift checklist item reopened after its site closed: refused.

Hand calculation first (today 2027-01-11): Alpha1646S4 opened
2026-12-01. LP-1646S4 load 10 t on chart 20 t = 50.00% of
chart, planned 2027-01-07. Item C1: pending 1, done 0. C1 done
2027-01-08: done 1, pending 0. Closing the site 2027-01-08
stands. Reopening C1 on 2027-01-11 must be refused naming
Alpha1646S4 closed 2027-01-08, C1 stays done 2027-01-08,
because deciding it again dated after the closure is already
refused. Control: Beta1646S4 closed 2027-01-11 itself, reopening
2027-01-11 stands and checking again 2027-01-11 stands.
Control: Gamma1646S4 still open, reopening 2027-01-11 stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftChecklistReopenSiteClosedMain1646s4Tests(unittest.TestCase):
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

    def post_refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body, (path, status, body[-600:]))

    def make_site_plan_item(self, tag: str) -> tuple[int, int, int]:
        self.post_ok(
            "/sites",
            {
                "name": f"{tag}1646S4",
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
        site_pk = int(self.sql(f"SELECT id FROM sites WHERE name='{tag}1646S4'")[0][0])
        self.post_ok(
            "/lifts",
            {
                "plan_id": f"LP-{tag}1646S4",
                "site_id": str(site_pk),
                "crane": f"Mobile{tag}1646S4",
                "load_description": f"Precast{tag}1646S4",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar1646S4",
                "planned_date": "2027-01-07",
                "notes": "",
            },
        )
        plan_pk = int(
            self.sql(f"SELECT id FROM lift_plans WHERE plan_id='LP-{tag}1646S4'")[0][0]
        )
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_add",
                "item_id": "C1",
                "label": f"Ground bearing{tag}1646S4",
            },
        )
        item_pk = int(
            self.sql(f"SELECT id FROM lift_checklist_items WHERE plan_pk={plan_pk}")[0][
                0
            ]
        )
        return site_pk, plan_pk, item_pk

    def item(self, item_pk: int) -> tuple[Any, ...]:
        return self.sql(
            "SELECT status, checked_date, withdrawn FROM "
            f"lift_checklist_items WHERE id={item_pk}"
        )[0]

    def check_item(self, plan_pk: int, item_pk: int, day: str) -> None:
        self.post_ok(
            f"/lifts/{plan_pk}",
            {
                "form": "checklist_check",
                "item_pk": str(item_pk),
                "checked_by": "Mona1646S4",
                "checked_date": day,
            },
        )

    def reopen_fields(self, item_pk: int) -> dict[str, str]:
        return {
            "form": "checklist_reopen",
            "item_pk": str(item_pk),
            "reason": "ground softened1646S4",
            "actor": "Mona1646S4",
            "event_date": "2027-01-11",
        }

    def close_site(self, site_pk: int, day: str) -> None:
        self.post_ok(
            f"/sites/{site_pk}/close",
            {"closed_date": day, "closure_reason": "work finished1646S4"},
        )

    def test_reopen_after_site_closed_refused(self) -> None:
        site_pk, plan_pk, item_pk = self.make_site_plan_item("Alpha")
        self.assertEqual(self.item(item_pk), ("pending", "", 0))
        self.check_item(plan_pk, item_pk, "2027-01-08")
        self.assertEqual(self.item(item_pk), ("done", "2027-01-08", 0))
        self.close_site(site_pk, "2027-01-08")

        self.post_refused(
            f"/lifts/{plan_pk}",
            self.reopen_fields(item_pk),
            "Alpha1646S4",
            "2027-01-08",
        )
        self.assertEqual(self.item(item_pk), ("done", "2027-01-08", 0))

        # Closure day itself stands: reopen and check again today.
        site_pk, plan_pk, item_pk = self.make_site_plan_item("Beta")
        self.check_item(plan_pk, item_pk, "2027-01-08")
        self.close_site(site_pk, "2027-01-11")
        self.post_ok(f"/lifts/{plan_pk}", self.reopen_fields(item_pk))
        self.assertEqual(self.item(item_pk), ("pending", "", 0))
        self.check_item(plan_pk, item_pk, "2027-01-11")
        self.assertEqual(self.item(item_pk), ("done", "2027-01-11", 0))

        # Open site: reopening stands.
        _site_pk, plan_pk, item_pk = self.make_site_plan_item("Gamma")
        self.check_item(plan_pk, item_pk, "2027-01-08")
        self.post_ok(f"/lifts/{plan_pk}", self.reopen_fields(item_pk))
        self.assertEqual(self.item(item_pk), ("pending", "", 0))


if __name__ == "__main__":
    unittest.main()
