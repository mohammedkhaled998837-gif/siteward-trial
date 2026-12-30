"""Operator board: crane lift plans per operator at a date.

Hand calculation first (README, Crane lift plans: 29 CFR
1926.1417(c)(1)/(o)(1)/(o)(3); no federal critical threshold,
so each plan's entered threshold decides critical, and no
operator quota is assumed), as of 2027-02-10:
- =Mona3861 <b>Op</b>: LP-M1 site A crane A3861 planned
  2027-02-01, 18/24 = 75.00%, threshold 75 -> critical, not
  above 75; approved 2027-01-30, completed 2027-02-01.
  LP-M2 site B crane B3861 planned 2027-02-03, 19.2/24 =
  80.00%, critical and above 75; approved 2027-02-02, not
  completed, past planned date 7 days, 1 pending checklist
  item. LP-M3 site A crane A3861 planned 2027-01-20,
  12/24 = 50.00%, threshold 60, planned, past planned date
  21 days, the oldest. LP-MW withdrawn and LP-MF planned
  2027-02-15 after the as-of date, both apart. Live 3,
  planned 1, approved 1, completed 1, critical 2, above 75
  percent 1, past planned date 2, pending checklist items 1,
  cranes 2, sites 2, highest LP-M2 at 80.00%, completed
  share 1/3 = 33.33%.
- Omar3861: LP-O1 planned 2027-02-09, 6/12 = 50.00%,
  threshold 40 -> critical; approved 2027-02-11, after the
  as-of date, so planned then and past planned date 1 day.
  LP-O2 planned 2027-02-10, 3/12 = 25.00%, approved
  2027-02-09, completed 2027-02-10. Live 2, planned 1,
  approved 0, completed 1, critical 1, above 75 percent 0,
  past planned date 1, pending 0, cranes 1, sites 1,
  highest LP-O1 at 50.00%, share 1/2 = 50.00%.
- Sara3861: only withdrawn LP-S1, apart. Live 0, share
  undefined, no live plan by then.
Totals: operators 3, live plans 5, planned 2, approved 1,
completed 2, critical 3, above 75 percent 1, past planned
date 3, pending checklist items 1, withdrawn 2, planned
after as-of 1, completed share 2/5 = 40.00%.
CSV: header + 3 rows, asof in every row, formula operator
escaped. Checking LP-M2's pending item and completing it on
2027-02-10 from its screen moves the board: completed 3,
share 60.00%, past planned date 2, pending 0; Mona3861
completed 2, share 66.67%.
No as-of: no counts; CSV without as-of refused by name; a
bad as-of named with no counts.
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
from tests.test_lift_board3551 import SITE

ASOF = "2027-02-10"
MONA = "=Mona3861 <b>Op</b>"


class OperatorBoard3861Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3861", "Site B3861"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add("LP-M1", "1", "Crane A3861", "18", "24", "75", MONA, "2027-02-01")
        self.approve("LP-M1", "2027-01-30")
        self.complete("LP-M1", "2027-02-01")
        self.add("LP-M2", "2", "Crane B3861", "19.2", "24", "75", MONA, "2027-02-03")
        self.approve("LP-M2", "2027-02-02")
        self.item("LP-M2", "M2-C1")
        self.add("LP-M3", "1", "Crane A3861", "12", "24", "60", MONA, "2027-01-20")
        self.add("LP-MW", "1", "Crane A3861", "6", "24", "75", MONA, "2027-02-01")
        self.withdraw("LP-MW")
        self.add("LP-MF", "1", "Crane A3861", "6", "24", "75", MONA, "2027-02-15")
        self.add("LP-O1", "1", "Crane A3861", "6", "12", "40", "Omar3861", "2027-02-09")
        self.approve("LP-O1", "2027-02-11")
        self.add("LP-O2", "1", "Crane A3861", "3", "12", "90", "Omar3861", "2027-02-10")
        self.approve("LP-O2", "2027-02-09")
        self.complete("LP-O2", "2027-02-10")
        self.add("LP-S1", "1", "Crane A3861", "6", "24", "75", "Sara3861", "2027-02-01")
        self.withdraw("LP-S1")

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
        self,
        plan_id: str,
        site: str,
        crane: str,
        load: str,
        cap: str,
        thr: str,
        operator: str,
        planned: str,
    ) -> None:
        self.post_ok(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": site,
                "crane": crane,
                "load_description": f"Load {plan_id}",
                "load_weight": load,
                "weight_unit": "t",
                "weight_source": "Maker plate3861",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": cap,
                "critical_threshold_percent": thr,
                "operator": operator,
                "planned_date": planned,
                "notes": "",
            },
        )

    def approve(self, plan_id: str, when: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "approve", "approved_by": "Dina3861", "approved_date": when},
        )

    def complete(self, plan_id: str, when: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "complete", "actor": "Dina3861", "completed_date": when},
        )

    def withdraw(self, plan_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {
                "form": "withdraw",
                "reason": "Load cancelled3861",
                "actor": "Dina3861",
                "event_date": "2027-02-05",
            },
        )

    def item(self, plan_id: str, item_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "checklist_add", "item_id": item_id, "label": f"Check {item_id}"},
        )

    def test_board_counts_csv_and_screen_move(self) -> None:
        body = self.get_ok(f"/operator-board?asof={ASOF}")
        for needle in (
            "Operator board",
            "operators: 3",
            "live plans: 5",
            "planned: 2",
            "approved: 1",
            "completed: 2",
            "critical: 3",
            "above 75 percent: 1",
            "past planned date: 3",
            "pending checklist items: 1",
            "withdrawn: 2",
            "planned after as-of: 1",
            "completed share: 40.00%",
            "&lt;b&gt;Op&lt;/b&gt;",
            "3 live · planned 1 · approved 1 · completed 1",
            "critical 2 · above 75 percent 1",
            "pending checklist items 1",
            "2 cranes · 2 sites",
            "33.33%",
            "LP-M3",
            "planned 2027-01-20, past planned date 21 days",
            "LP-M2",
            "80.00%",
            "Omar3861",
            "2 live · planned 1 · approved 0 · completed 1",
            "50.00%",
            "Sara3861",
            "no live plan by then",
            "undefined",
            "/operator-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)

        status, _h, text = self.c.request("GET", f"/operator-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3861", text)
        by_op = {r[1]: r for r in rows[1:]}
        mona = by_op["'=Mona3861 <b>Op</b>"]
        self.assertEqual(
            mona[2:],
            [
                "3",
                "1",
                "1",
                "1",
                "2",
                "1",
                "2",
                "1",
                "2",
                "2",
                "33.33%",
                "LP-M3",
                "2027-01-20",
                "21",
                "LP-M2",
                "80.00%",
                "1",
                "1",
            ],
        )
        self.assertEqual(by_op["Sara3861"][2], "0")
        self.assertEqual(by_op["Sara3861"][12], "undefined")

        # Screen move: check the pending item, complete LP-M2.
        item_pk = self.sql("SELECT id FROM lift_checklist_items WHERE item_id='M2-C1'")[
            0
        ][0]
        self.post_ok(
            f"/lifts/{self.pk('LP-M2')}",
            {
                "form": "checklist_check",
                "item_pk": str(item_pk),
                "checked_by": "Nadia3861",
                "checked_date": ASOF,
            },
        )
        self.complete("LP-M2", ASOF)
        body = self.get_ok(f"/operator-board?asof={ASOF}")
        for needle in (
            "completed: 3",
            "completed share: 60.00%",
            "past planned date: 2",
            "pending checklist items: 0",
            "3 live · planned 1 · approved 0 · completed 2",
            "66.67%",
        ):
            self.assertIn(needle, body)

    def test_no_asof_bad_asof_and_csv_refusal(self) -> None:
        body = self.get_ok("/operator-board")
        self.assertIn("no date is assumed", body)
        self.assertNotIn("live plans:", body)
        bad = self.get_ok("/operator-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live plans:", bad)
        _status, _h, text = self.c.request("GET", "/operator-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
