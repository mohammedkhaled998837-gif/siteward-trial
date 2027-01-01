"""Lift director board counts a respelled director once.

Hand calculation first, as of 2027-02-10 (see task sheet
wd143000): "Mona 143000" approved LP-A143000 8/10=80.00%
threshold75 planned 2027-01-20 approved 2027-01-19 (approved,
critical, above 75, past 21 days); the same person respelled
"mona  143000" approved LP-B143000 6/10=60.00% threshold50
planned 2027-02-01 approved 2027-01-30 completed 2027-02-02
(completed, critical), crane and operator respelled too;
Omar143000 LP-C143000 9/10 threshold95 planned 2027-02-09
approved 2027-02-08 (approved, above 75, past 1 day).
Directors 2 not 3, live 3, approved 2, completed 1, critical
2, above 75: 2, past 2, pending 0, share 33.33%. Mona row
live2 approved1 completed1 critical2 above1 past1, cranes1
sites2 operators1, share 50.00%, highest LP-A143000 80.00%.
CSV header + 2 rows, live sum 3. Completing LP-A143000 on
2027-02-10: completed 2, share 66.67%, past 1, Mona 100.00%.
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


class LiftDirectorBoardRespelledWd143000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A143000", "Site B143000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add(
            "LP-A143000", "1", "Crane A143000", "8", "75", "Op A143000", "2027-01-20"
        )
        self.approve("LP-A143000", "Mona 143000", "2027-01-19")
        self.add(
            "LP-B143000", "2", "crane  a143000", "6", "50", "op  a143000", "2027-02-01"
        )
        self.approve("LP-B143000", "mona  143000", "2027-01-30")
        self.complete("LP-B143000", "2027-02-02")
        self.add(
            "LP-C143000", "1", "Crane A143000", "9", "95", "Op A143000", "2027-02-09"
        )
        self.approve("LP-C143000", "Omar143000", "2027-02-08")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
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
                "weight_source": "Maker plate143000",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "10",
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
            {"form": "complete", "actor": "Dina143000", "completed_date": when},
        )

    def test_respelled_director_counted_once(self) -> None:
        body = self.get_ok(f"/lift-director-board?asof={ASOF}")
        for needle in (
            "lift directors: 2",
            "live plans: 3",
            "approved: 2",
            "completed: 1",
            "critical: 2",
            "above 75 percent: 2",
            "past planned date: 2",
            "pending checklist items: 0",
            "completed share: 33.33%",
            "Mona 143000",
            "2 live · approved 1 · completed 1",
            "critical 2 · above 75 percent 1",
            "1 cranes · 2 sites · 1 operators",
            "50.00%",
            "LP-A143000",
            "planned 2027-01-20, past planned date 21 days",
            "80.00%",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 143000"), 1)

        status, _h, text = self.c.request(
            "GET", f"/lift-director-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 143000"), 1)
        mona = {r[1]: r for r in rows[1:]}["Mona 143000"]
        self.assertEqual(
            mona[2:],
            [
                "2",
                "1",
                "1",
                "2",
                "1",
                "1",
                "0",
                "1",
                "2",
                "1",
                "50.00%",
                "LP-A143000",
                "2027-01-20",
                "21",
                "LP-A143000",
                "80.00%",
                "0",
                "0",
            ],
        )

        self.complete("LP-A143000", ASOF)
        body = self.get_ok(f"/lift-director-board?asof={ASOF}")
        for needle in (
            "lift directors: 2",
            "completed: 2",
            "completed share: 66.67%",
            "past planned date: 1",
            "2 live · approved 0 · completed 2",
            "100.00%",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
