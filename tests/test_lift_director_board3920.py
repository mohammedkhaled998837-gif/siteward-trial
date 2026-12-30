"""Lift director board: crane lift plans per lift director.

Hand calculation first (README, Crane lift plans: 29 CFR
1926.1417(c)(1)/(o)(1)/(o)(3); no federal critical threshold,
so each plan's entered threshold decides critical, and no
director quota is assumed), as of 2027-02-10:
- =Mona3920 <x>: LP-M1 site1 crane C1 operator Op1 8/10 =
  80.00%, threshold 75, planned 2027-01-20, approved
  2027-01-19, 1 pending checklist item: live approved,
  critical, above 75, past planned date 21 days. LP-M2
  site2 crane C2 operator Op2 6/10 = 60.00%, threshold 50,
  planned 2027-02-01, approved 2027-01-30, completed
  2027-02-02: live completed, critical. LP-W1 approved
  2027-01-10 then withdrawn, apart. Live 2, approved 1,
  completed 1, critical 2, above 75 percent 1, past planned
  date 1, pending 1, cranes 2, sites 2, operators 2,
  highest LP-M1 80.00%, completed share 50.00%.
- Omar3920: LP-O1 9/10 = 90.00%, threshold 95, planned
  2027-02-09, approved 2027-02-08: live approved, not
  critical, above 75, past planned date 1 day, share 0.00%.
- Sara3920: LP-S1 approved 2027-02-15, after the as-of
  date, apart. Live 0, share undefined.
Totals: directors 3, live plans 3, approved 2, completed 1,
critical 2, above 75 percent 2, past planned date 2,
pending checklist items 1, withdrawn 1, approved after
as-of 1, completed share 33.33%.
CSV: header + 3 rows, asof in every row, formula director
escaped. Checking LP-M1's pending item and completing it on
2027-02-10 from its screen moves the board: completed 2,
share 66.67%, past planned date 1, pending 0; Mona3920
share 100.00%.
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
MONA = "=Mona3920 <x>"


class LiftDirectorBoard3920Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3920", "Site B3920"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add("LP-M1", "1", "Crane C13920", "8", "10", "75", "Op13920", "2027-01-20")
        self.approve("LP-M1", MONA, "2027-01-19")
        self.item("LP-M1", "M1-C1")
        self.add("LP-M2", "2", "Crane C23920", "6", "10", "50", "Op23920", "2027-02-01")
        self.approve("LP-M2", MONA, "2027-01-30")
        self.complete("LP-M2", "2027-02-02")
        self.add("LP-W1", "1", "Crane C13920", "5", "10", "75", "Op13920", "2027-01-15")
        self.approve("LP-W1", MONA, "2027-01-10")
        self.withdraw("LP-W1")
        self.add("LP-O1", "1", "Crane C13920", "9", "10", "95", "Op13920", "2027-02-09")
        self.approve("LP-O1", "Omar3920", "2027-02-08")
        self.add("LP-S1", "1", "Crane C13920", "5", "10", "75", "Op13920", "2027-02-16")
        self.approve("LP-S1", "Sara3920", "2027-02-15")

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
                "weight_source": "Maker plate3920",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": cap,
                "critical_threshold_percent": thr,
                "operator": operator,
                "planned_date": planned,
                "notes": "",
            },
        )

    def approve(self, plan_id: str, by: str, when: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "approve", "approved_by": by, "approved_date": when},
        )

    def complete(self, plan_id: str, when: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "complete", "actor": "Dina3920", "completed_date": when},
        )

    def withdraw(self, plan_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {
                "form": "withdraw",
                "reason": "Load cancelled3920",
                "actor": "Dina3920",
                "event_date": "2027-02-05",
            },
        )

    def item(self, plan_id: str, item_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "checklist_add", "item_id": item_id, "label": f"Check {item_id}"},
        )

    def test_board_counts_csv_and_screen_move(self) -> None:
        body = self.get_ok(f"/lift-director-board?asof={ASOF}")
        for needle in (
            "Lift director board",
            "lift directors: 3",
            "live plans: 3",
            "approved: 2",
            "completed: 1",
            "critical: 2",
            "above 75 percent: 2",
            "past planned date: 2",
            "pending checklist items: 1",
            "withdrawn: 1",
            "approved after as-of: 1",
            "completed share: 33.33%",
            "&lt;x&gt;",
            "2 live · approved 1 · completed 1",
            "critical 2 · above 75 percent 1",
            "pending checklist items 1",
            "2 cranes · 2 sites · 2 operators",
            "50.00%",
            "LP-M1",
            "planned 2027-01-20, past planned date 21 days",
            "80.00%",
            "Omar3920",
            "1 live · approved 1 · completed 0",
            "90.00%",
            "Sara3920",
            "no live approved plan by then",
            "undefined",
            "/lift-director-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)

        status, _h, text = self.c.request(
            "GET", f"/lift-director-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3920", text)
        by_dir = {r[1]: r for r in rows[1:]}
        mona = by_dir["'=Mona3920 <x>"]
        self.assertEqual(
            mona[2:],
            [
                "2",
                "1",
                "1",
                "2",
                "1",
                "1",
                "1",
                "2",
                "2",
                "2",
                "50.00%",
                "LP-M1",
                "2027-01-20",
                "21",
                "LP-M1",
                "80.00%",
                "1",
                "0",
            ],
        )
        self.assertEqual(by_dir["Sara3920"][2], "0")
        self.assertEqual(by_dir["Sara3920"][12], "undefined")

        # Screen move: check the pending item, complete LP-M1.
        item_pk = self.sql("SELECT id FROM lift_checklist_items WHERE item_id='M1-C1'")[
            0
        ][0]
        self.post_ok(
            f"/lifts/{self.pk('LP-M1')}",
            {
                "form": "checklist_check",
                "item_pk": str(item_pk),
                "checked_by": "Nadia3920",
                "checked_date": ASOF,
            },
        )
        self.complete("LP-M1", ASOF)
        body = self.get_ok(f"/lift-director-board?asof={ASOF}")
        for needle in (
            "completed: 2",
            "completed share: 66.67%",
            "past planned date: 1",
            "pending checklist items: 0",
            "2 live · approved 0 · completed 2",
            "100.00%",
        ):
            self.assertIn(needle, body)

    def test_no_asof_bad_asof_and_csv_refusal(self) -> None:
        body = self.get_ok("/lift-director-board")
        self.assertIn("no date is assumed", body)
        self.assertNotIn("live plans:", body)
        bad = self.get_ok("/lift-director-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live plans:", bad)
        _status, _h, text = self.c.request("GET", "/lift-director-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
