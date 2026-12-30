"""Crane board: crane lift plans per crane at a date.

Hand calculation first (README, Crane lift plans: 29 CFR
1926.1417(c)(1)/(o)(1)/(o)(3); no federal critical threshold,
so each plan's entered threshold decides critical, and no
crane quota is assumed), as of 2027-02-10:
- =Mona4021 <b>Crane</b>: LP-A1 site 1 operator Omar4021
  planned 2027-02-01, 18/24 = 75.00%, threshold 75 ->
  critical, not above 75; approved 2027-01-30, completed
  2027-02-01. LP-A2 site 2 operator Karim4021 planned
  2027-02-03, 19.2/24 = 80.00%, critical and above 75;
  approved 2027-02-02, not completed, past planned date
  7 days, 1 pending checklist item. LP-A3 site 1 operator
  Omar4021 planned 2027-01-20, 12/24 = 50.00%, threshold
  60, planned, past planned date 21 days, the oldest.
  LP-AW withdrawn and LP-AF planned 2027-02-15 after the
  as-of date, both apart. Live 3, planned 1, approved 1,
  completed 1, critical 2, above 75 percent 1, past planned
  date 2, pending checklist items 1, operators 2, sites 2,
  highest LP-A2 at 80.00%, completed share 1/3 = 33.33%.
- Crane B4021: LP-B1 planned 2027-02-09, 6/12 = 50.00%,
  threshold 40 -> critical; approved 2027-02-11, after the
  as-of date, so planned then and past planned date 1 day.
  LP-B2 planned 2027-02-10, 3/12 = 25.00%, approved
  2027-02-09, completed 2027-02-10. Live 2, planned 1,
  approved 0, completed 1, critical 1, above 75 percent 0,
  past planned date 1, pending 0, operators 1, sites 1,
  highest LP-B1 at 50.00%, share 1/2 = 50.00%.
- Crane C4021: only withdrawn LP-C1, apart. Live 0, share
  undefined, no live plan by then.
Totals: cranes 3, live plans 5, planned 2, approved 1,
completed 2, critical 3, above 75 percent 1, past planned
date 3, pending checklist items 1, withdrawn 2, planned
after as-of 1, completed share 2/5 = 40.00%.
CSV: header + 3 rows, asof in every row, formula crane
escaped. Checking LP-A2's pending item and completing it on
2027-02-10 from its screen moves the board: completed 3,
share 60.00%, past planned date 2, pending 0; the Mona4021
crane completed 2, share 66.67%.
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
MONA = "=Mona4021 <b>Crane</b>"


class CraneBoard4021Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A4021", "Site B4021"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add("LP-A1", "1", MONA, "18", "24", "75", "Omar4021", "2027-02-01")
        self.approve("LP-A1", "2027-01-30")
        self.complete("LP-A1", "2027-02-01")
        self.add("LP-A2", "2", MONA, "19.2", "24", "75", "Karim4021", "2027-02-03")
        self.approve("LP-A2", "2027-02-02")
        self.item("LP-A2", "A2-C1")
        self.add("LP-A3", "1", MONA, "12", "24", "60", "Omar4021", "2027-01-20")
        self.add("LP-AW", "1", MONA, "6", "24", "75", "Omar4021", "2027-02-01")
        self.withdraw("LP-AW")
        self.add("LP-AF", "1", MONA, "6", "24", "75", "Omar4021", "2027-02-15")
        self.add("LP-B1", "1", "Crane B4021", "6", "12", "40", "Sara4021", "2027-02-09")
        self.approve("LP-B1", "2027-02-11")
        self.add("LP-B2", "1", "Crane B4021", "3", "12", "90", "Sara4021", "2027-02-10")
        self.approve("LP-B2", "2027-02-09")
        self.complete("LP-B2", "2027-02-10")
        self.add("LP-C1", "1", "Crane C4021", "6", "24", "75", "Sara4021", "2027-02-01")
        self.withdraw("LP-C1")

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
                "weight_source": "Maker plate4021",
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
            {"form": "approve", "approved_by": "Dina4021", "approved_date": when},
        )

    def complete(self, plan_id: str, when: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "complete", "actor": "Dina4021", "completed_date": when},
        )

    def withdraw(self, plan_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {
                "form": "withdraw",
                "reason": "Load cancelled4021",
                "actor": "Dina4021",
                "event_date": "2027-02-05",
            },
        )

    def item(self, plan_id: str, item_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "checklist_add", "item_id": item_id, "label": f"Check {item_id}"},
        )

    def test_board_counts_csv_and_screen_move(self) -> None:
        body = self.get_ok(f"/crane-board?asof={ASOF}")
        for needle in (
            "Crane board",
            "cranes: 3",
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
            "&lt;b&gt;Crane&lt;/b&gt;",
            "3 live · planned 1 · approved 1 · completed 1",
            "critical 2 · above 75 percent 1",
            "pending checklist items 1",
            "2 operators · 2 sites",
            "33.33%",
            "LP-A3",
            "planned 2027-01-20, past planned date 21 days",
            "LP-A2",
            "80.00%",
            "Crane B4021",
            "2 live · planned 1 · approved 0 · completed 1",
            "50.00%",
            "Crane C4021",
            "no live plan by then",
            "undefined",
            "/crane-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)

        status, _h, text = self.c.request("GET", f"/crane-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona4021", text)
        by_crane = {r[1]: r for r in rows[1:]}
        mona = by_crane["'=Mona4021 <b>Crane</b>"]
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
                "LP-A3",
                "2027-01-20",
                "21",
                "LP-A2",
                "80.00%",
                "1",
                "1",
            ],
        )
        self.assertEqual(by_crane["Crane C4021"][2], "0")
        self.assertEqual(by_crane["Crane C4021"][12], "undefined")

        # Screen move: check the pending item, complete LP-A2.
        item_pk = self.sql("SELECT id FROM lift_checklist_items WHERE item_id='A2-C1'")[
            0
        ][0]
        self.post_ok(
            f"/lifts/{self.pk('LP-A2')}",
            {
                "form": "checklist_check",
                "item_pk": str(item_pk),
                "checked_by": "Nadia4021",
                "checked_date": ASOF,
            },
        )
        self.complete("LP-A2", ASOF)
        body = self.get_ok(f"/crane-board?asof={ASOF}")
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
        body = self.get_ok("/crane-board")
        self.assertIn("no date is assumed", body)
        self.assertNotIn("live plans:", body)
        bad = self.get_ok("/crane-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live plans:", bad)
        _status, _h, text = self.c.request("GET", "/crane-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
