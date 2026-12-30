"""Lift board: crane lift plans per site at an entered date.

Hand calculation first (29 CFR 1926.1417(c)(1)/(o)(1)/(o)(3);
no federal critical threshold, so each plan's entered threshold
decides critical), as of 2027-02-10:
- Site A3551: LP-A1 planned 2027-02-01, 18/24 = 75.00%,
  threshold 75 -> critical, not above 75; approved 2027-01-30,
  completed 2027-02-01. LP-A2 planned 2027-02-03, 19.2/24 =
  80.00%, critical and above 75; approved 2027-02-02, not
  completed, past planned date 7 days, 1 pending checklist
  item added after approval. LP-A3 planned 2027-02-10 (the
  as-of day itself), 9/24 = 37.50%, threshold 50, planned,
  2 pending items. LP-A4 planned 2027-01-20, 12/24 = 50.00%,
  threshold 60, planned, past planned date 21 days, the
  oldest. LP-A5 planned 2027-02-15, after the as-of date,
  apart. LP-A6 withdrawn, apart. Live 4, planned 2, approved
  1, completed 1, critical 2, above 75 percent 1, past planned
  date 2, pending checklist items 3, completed share
  1/4 = 25.00%, highest LP-A2 at 80.00%.
- Site B3551: LP-B1 planned 2027-02-09, 6/12 = 50.00%,
  threshold 40 -> critical; approved 2027-02-11, after the
  as-of date, so planned then and past planned date 1 day.
  LP-B2 planned 2027-02-10, 3/12 = 25.00%, approved
  2027-02-09, completed 2027-02-10. Live 2, planned 1,
  approved 0, completed 1, critical 1, above 75 percent 0,
  past planned date 1, pending 0, share 1/2 = 50.00%.
- Site C3551: no plan, no live plan, share undefined.
- Site =D3551: LP-D1 withdrawn only, share undefined.
Totals: sites 4, with live plan 2, no live plan 2, live
plans 6, planned 3, approved 1, completed 2, critical 3,
above 75 percent 1, past planned date 3, pending checklist
items 3, withdrawn 2, planned after as-of 1, completed share
2/6 = 33.33%.
CSV: header + 4 rows, asof in every row, formula site escaped.
Checking LP-A2's pending item and completing it on
2027-02-10 from its screen moves the board: A completed 2,
share 50.00%; totals completed 3, share 50.00%, past planned
date 2, pending 2.
No as-of: no counts; CSV without as-of refused by name; a bad
as-of named with no counts.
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

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
ASOF = "2027-02-10"


class LiftBoard3551Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3551", "Site B3551", "Site C3551", "=D3551"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add("LP-A1", "1", "18", "24", "75", "2027-02-01")
        self.approve("LP-A1", "2027-01-30")
        self.complete("LP-A1", "2027-02-01")
        self.add("LP-A2", "1", "19.2", "24", "75", "2027-02-03")
        self.approve("LP-A2", "2027-02-02")
        self.item("LP-A2", "A2-C1")
        self.add("LP-A3", "1", "9", "24", "50", "2027-02-10")
        self.item("LP-A3", "A3-C1")
        self.item("LP-A3", "A3-C2")
        self.add("LP-A4", "1", "12", "24", "60", "2027-01-20")
        self.add("LP-A5", "1", "6", "24", "75", "2027-02-15")
        self.add("LP-A6", "1", "6", "24", "75", "2027-02-01")
        self.withdraw("LP-A6")
        self.add("LP-B1", "2", "6", "12", "40", "2027-02-09")
        self.approve("LP-B1", "2027-02-11")
        self.add("LP-B2", "2", "3", "12", "90", "2027-02-10")
        self.approve("LP-B2", "2027-02-09")
        self.complete("LP-B2", "2027-02-10")
        self.add("LP-D1", "4", "6", "24", "75", "2027-02-01")
        self.withdraw("LP-D1")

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

    def pk(self, plan_id: str) -> int:
        return int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id=?", (plan_id,))[0][0]
        )

    def add(
        self, plan_id: str, site: str, load: str, cap: str, thr: str, planned: str
    ) -> None:
        self.post_ok(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": site,
                "crane": f"Crane {plan_id}",
                "load_description": f"Load {plan_id}",
                "load_weight": load,
                "weight_unit": "t",
                "weight_source": "Maker plate3551",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": cap,
                "critical_threshold_percent": thr,
                "operator": "Omar3551",
                "planned_date": planned,
                "notes": "",
            },
        )

    def approve(self, plan_id: str, when: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "approve", "approved_by": "Dina3551", "approved_date": when},
        )

    def complete(self, plan_id: str, when: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {
                "form": "complete",
                "actor": "Dina3551",
                "completed_date": when,
            },
        )

    def withdraw(self, plan_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {
                "form": "withdraw",
                "reason": "Load cancelled3551",
                "actor": "Dina3551",
                "event_date": "2027-02-05",
            },
        )

    def item(self, plan_id: str, item_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "checklist_add", "item_id": item_id, "label": f"Check {item_id}"},
        )

    def test_board_counts_csv_and_screen_move(self) -> None:
        body = self.get_ok(f"/lift-board?asof={ASOF}")
        for needle in (
            "sites: 4",
            "with live plan: 2",
            "no live plan: 2",
            "live plans: 6",
            "planned: 3",
            "approved: 1",
            "completed: 2",
            "critical: 3",
            "above 75 percent: 1",
            "past planned date: 3",
            "pending checklist items: 3",
            "withdrawn: 2",
            "planned after as-of: 1",
            "33.33%",
            "Site A3551",
            "4 live · planned 2 · approved 1 · completed 1",
            "critical 2 · above 75 percent 1",
            "pending checklist items 3",
            "25.00%",
            "LP-A4",
            "planned 2027-01-20, past planned date 21 days",
            "LP-A2",
            "80.00%",
            "Site B3551",
            "2 live · planned 1 · approved 0 · completed 1",
            "50.00%",
            "Site C3551",
            "no live plan",
            "undefined",
            "1 withdrawn · 1 planned after as-of",
        ):
            self.assertIn(needle, body)

        status, _h, text = self.c.request("GET", f"/lift-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=D3551", by_site)
        self.assertEqual(by_site["'=D3551"][2], "0")
        self.assertIn("'=D3551", text)
        a = by_site["Site A3551"]
        self.assertEqual(a[2:9], ["4", "2", "1", "1", "2", "1", "2"])
        self.assertEqual(a[9], "3")
        self.assertEqual(a[10], "25.00%")
        self.assertEqual(a[11], "LP-A4")
        self.assertEqual(a[13], "21")
        self.assertEqual(a[14], "LP-A2")
        self.assertEqual(a[15], "80.00%")

        # Screen move: check the pending item, complete LP-A2.
        item_pk = self.sql("SELECT id FROM lift_checklist_items WHERE item_id='A2-C1'")[
            0
        ][0]
        self.post_ok(
            f"/lifts/{self.pk('LP-A2')}",
            {
                "form": "checklist_check",
                "item_pk": str(item_pk),
                "checked_by": "Nadia3551",
                "checked_date": ASOF,
            },
        )
        self.complete("LP-A2", ASOF)
        body = self.get_ok(f"/lift-board?asof={ASOF}")
        for needle in (
            "completed: 3",
            "past planned date: 2",
            "pending checklist items: 2",
            "50.00%",
            "4 live · planned 2 · approved 0 · completed 2",
        ):
            self.assertIn(needle, body)

    def test_no_asof_bad_asof_and_csv_refusal(self) -> None:
        body = self.get_ok("/lift-board")
        self.assertIn("Enter the as-of date", body)
        self.assertNotIn("live plans:", body)
        body = self.get_ok("/lift-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("live plans:", body)
        body = self.get_ok("/lift-board.csv")
        self.assertIn("asof is empty", body)


if __name__ == "__main__":
    unittest.main()
