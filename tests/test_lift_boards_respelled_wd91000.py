"""Lift boards: a respelled operator or crane counts once.

Hand calculation first, as of 2027-02-10:
- "Mona 91000": LP-91000A site A crane "Crane 91000" planned
  2027-02-01, 18/24 = 75.00%, threshold 75 critical, approved
  2027-01-30, completed 2027-02-01.
- Same operator respelled "mona  91000": LP-91000B site B crane
  "crane  91000" planned 2027-02-03, 19.2/24 = 80.00%, critical
  and above 75, approved 2027-02-02, not completed, past planned
  date 7 days, 1 pending checklist item.
  One Mona row: live 2, planned 0, approved 1, completed 1,
  critical 2, above 75 percent 1, past planned date 1, pending 1,
  cranes 1 (the same crane respelled), sites 2, highest
  LP-91000B at 80.00%, completed share 50.00%.
- Omar91000: LP-91000C site A crane "Crane 91000" planned
  2027-02-09, 6/12 = 50.00%, threshold 40 critical, planned,
  past planned date 1 day. Live 1, share 0.00%.
Operator totals: operators 2, live plans 3, planned 1,
approved 1, completed 1, critical 3, above 75 percent 1, past
planned date 2, pending checklist items 1, completed share
33.33%. CSV header + 2 rows, "Mona 91000" once.
Crane board, same plans: cranes 1, live 3, operators 2 (Mona
respelled once + Omar), sites 2, share 33.33%.
Checking LP-91000B's item and completing it on 2027-02-10 from
its screen: completed 2, share 66.67%, past planned date 1,
pending 0, operators still 2, Mona completed 2, share 100.00%.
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


class LiftBoardsRespelledWd91000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A91000", "Site B91000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add(
            "LP-91000A",
            "1",
            "Crane 91000",
            "18",
            "24",
            "75",
            "Mona 91000",
            "2027-02-01",
        )
        self.approve("LP-91000A", "2027-01-30")
        self.complete("LP-91000A", "2027-02-01")
        self.add(
            "LP-91000B",
            "2",
            "crane  91000",
            "19.2",
            "24",
            "75",
            "mona  91000",
            "2027-02-03",
        )
        self.approve("LP-91000B", "2027-02-02")
        self.item("LP-91000B", "B91000-C1")
        self.add(
            "LP-91000C",
            "1",
            "Crane 91000",
            "6",
            "12",
            "40",
            "Omar91000",
            "2027-02-09",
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
                "weight_source": "Maker plate91000",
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
            {"form": "approve", "approved_by": "Dina91000", "approved_date": when},
        )

    def complete(self, plan_id: str, when: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "complete", "actor": "Dina91000", "completed_date": when},
        )

    def item(self, plan_id: str, item_id: str) -> None:
        self.post_ok(
            f"/lifts/{self.pk(plan_id)}",
            {"form": "checklist_add", "item_id": item_id, "label": f"Check {item_id}"},
        )

    def test_respelled_operator_and_crane_count_once(self) -> None:
        body = self.get_ok(f"/operator-board?asof={ASOF}")
        for needle in (
            "operators: 2",
            "live plans: 3",
            "planned: 1",
            "approved: 1",
            "completed: 1",
            "critical: 3",
            "above 75 percent: 1",
            "past planned date: 2",
            "pending checklist items: 1",
            "completed share: 33.33%",
            "Mona 91000",
            "2 live · planned 0 · approved 1 · completed 1",
            "critical 2 · above 75 percent 1",
            "1 cranes · 2 sites",
            "50.00%",
            "LP-91000B",
            "80.00%",
            "Omar91000",
            "0.00%",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  91000", body)

        status, _h, text = self.c.request("GET", f"/operator-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 91000"), 1)
        by_op = {r[1]: r for r in rows[1:]}
        self.assertEqual(
            by_op["Mona 91000"][2:],
            [
                "2",
                "0",
                "1",
                "1",
                "2",
                "1",
                "1",
                "1",
                "1",
                "2",
                "50.00%",
                "LP-91000B",
                "2027-02-03",
                "7",
                "LP-91000B",
                "80.00%",
                "0",
                "0",
            ],
        )

        crane = self.get_ok(f"/crane-board?asof={ASOF}")
        for needle in (
            "cranes: 1",
            "live plans: 3",
            "Crane 91000",
            "3 live · planned 1 · approved 1 · completed 1",
            "2 operators · 2 sites",
            "33.33%",
        ):
            self.assertIn(needle, crane)
        self.assertNotIn("crane  91000", crane)

        # Screen move: check the pending item, complete LP-91000B.
        item_pk = self.sql(
            "SELECT id FROM lift_checklist_items WHERE item_id='B91000-C1'"
        )[0][0]
        self.post_ok(
            f"/lifts/{self.pk('LP-91000B')}",
            {
                "form": "checklist_check",
                "item_pk": str(item_pk),
                "checked_by": "Nadia91000",
                "checked_date": ASOF,
            },
        )
        self.complete("LP-91000B", ASOF)
        body = self.get_ok(f"/operator-board?asof={ASOF}")
        for needle in (
            "operators: 2",
            "completed: 2",
            "completed share: 66.67%",
            "past planned date: 1",
            "pending checklist items: 0",
            "2 live · planned 0 · approved 0 · completed 2",
            "100.00%",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
