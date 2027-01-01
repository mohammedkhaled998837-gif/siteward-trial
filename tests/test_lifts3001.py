"""Crane lift plan register.

Hand calculation first (today 2027-01-11):
- LP-1 load 18 t, chart capacity 24 t at radius 20 m,
  manager threshold 75 -> 18/24 = 75.00% of chart, critical
  (at threshold), not above 75.
- LP-2 load 9 t, capacity 24 t, threshold 75 -> 37.50%,
  not critical.
- LP-3 load 30 t over capacity 24 t -> refused, not stored.
- Correct LP-2 load 9 -> 19.2 -> 80.00%, critical and
  above the 75 percent verification point.
- Approve and complete LP-1; completing unapproved LP-2
  refused. Withdraw and restore LP-2.
- Plans 2, critical 2, completed 1. Export header + 2 rows.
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


class Lifts3001Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site3001",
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

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, **over: str) -> None:
        fields = {
            "plan_id": "LP-1",
            "site_id": "1",
            "crane": "Mobile crane 3001",
            "load_description": "Precast beam",
            "load_weight": "18",
            "weight_unit": "t",
            "weight_source": "Maker plate",
            "radius": "20",
            "radius_unit": "m",
            "chart_capacity": "24",
            "critical_threshold_percent": "75",
            "operator": "Omar3001",
            "planned_date": "2027-01-12",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/lifts", fields)

    def pk(self, plan_id: str) -> int:
        return int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id=?", (plan_id,))[0][0]
        )

    def test_plan_percent_critical_approve_complete_export(self) -> None:
        self.add()
        self.add(plan_id="LP-2", load_weight="9", load_description="Rebar bundle")
        body = self.get_ok("/lifts")
        self.assertIn("Lift plans: 2", body)
        self.assertIn("critical: 1", body)
        self.assertIn("75.00%", body)
        self.assertIn("37.50%", body)

        # Refusals by name, nothing stored.
        for over, needle in (
            ({"plan_id": "LP-3", "load_weight": "30"}, "rated capacity"),
            ({"plan_id": "lp-1"}, "already recorded"),
            ({"plan_id": "LP-3", "load_weight": ""}, "load_weight is empty"),
            ({"plan_id": "LP-3", "chart_capacity": "0"}, "chart_capacity"),
            ({"plan_id": "LP-3", "radius": "-2"}, "radius"),
            (
                {"plan_id": "LP-3", "critical_threshold_percent": ""},
                "critical_threshold_percent is empty",
            ),
            (
                {"plan_id": "LP-3", "critical_threshold_percent": "101"},
                "critical_threshold_percent",
            ),
            ({"plan_id": "LP-3", "site_id": "99"}, "not a recorded site"),
            ({"plan_id": "LP-3", "weight_source": ""}, "weight_source is empty"),
        ):
            fields = {
                "plan_id": "LP-3",
                "site_id": "1",
                "crane": "Mobile crane 3001",
                "load_description": "Beam",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "24",
                "critical_threshold_percent": "75",
                "operator": "Omar3001",
                "planned_date": "2027-01-12",
                "notes": "",
                **over,
            }
            _s, _h, resp = self.c.post("/lifts", fields)
            self.assertIn(needle, resp, over)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM lift_plans"), [(2,)])

        # Completing before approval is refused.
        _s, _h, resp = self.c.post(
            f"/lifts/{self.pk('LP-2')}",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Dina3001",
            },
        )
        self.assertIn("not approved", resp)

        # Correct LP-2 load: 19.2/24 = 80.00%, critical, >75 flag.
        self.post_ok(
            f"/lifts/{self.pk('LP-2')}",
            {
                "form": "correct",
                "load_weight": "19.2",
                "chart_capacity": "24",
                "reason": "Weighed on site",
                "actor": "Dina3001",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/lifts/{self.pk('LP-2')}")
        self.assertIn("80.00%", detail)
        self.assertIn("critical", detail)
        self.assertIn("75 percent", detail)
        self.assertIn("9 -&gt; 19.2", detail)
        # Correction over chart is refused, old value kept.
        _s, _h, resp = self.c.post(
            f"/lifts/{self.pk('LP-2')}",
            {
                "form": "correct",
                "load_weight": "25",
                "chart_capacity": "24",
                "reason": "Heavier",
                "actor": "Dina3001",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("rated capacity", resp)
        self.assertIn("80.00%", self.get_ok(f"/lifts/{self.pk('LP-2')}"))

        # Approve and complete LP-1.
        self.post_ok(
            f"/lifts/{self.pk('LP-1')}",
            {
                "form": "approve",
                "approved_by": "Dina3001",
                "approved_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/lifts/{self.pk('LP-1')}",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Dina3001",
            },
        )
        body = self.get_ok("/lifts")
        self.assertIn("Lift plans: 2", body)
        self.assertIn("critical: 2", body)
        self.assertIn("completed: 1", body)

        # Withdraw and restore LP-2; counts follow.
        self.post_ok(
            f"/lifts/{self.pk('LP-2')}",
            {
                "form": "withdraw",
                "reason": "Lift postponed",
                "actor": "Dina3001",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Lift plans: 1", self.get_ok("/lifts"))
        self.post_ok(
            f"/lifts/{self.pk('LP-2')}",
            {
                "form": "restore",
                "reason": "Back on",
                "actor": "Dina3001",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Lift plans: 2", self.get_ok("/lifts"))

        rows = list(csv.reader(io.StringIO(self.get_ok("/lifts.csv"))))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0][0], "plan_id")
        by_id = {r[0]: r for r in rows[1:]}
        self.assertIn("75.00", by_id["LP-1"])
        self.assertIn("80.00", by_id["LP-2"])
        self.assertIn("completed", by_id["LP-1"])

    def test_flags_use_exact_ratio_not_rounded_percent(self) -> None:
        # 75004/100000 = 75.004% displays 75.00 but is above 75;
        # 74996/100000 = 74.996% displays 75.00 but is below the
        # entered 75 threshold. Flags follow the exact ratio.
        self.add(plan_id="LP-9", load_weight="75004", chart_capacity="100000")
        self.add(plan_id="LP-10", load_weight="74996", chart_capacity="100000")
        body = self.get_ok("/lifts")
        self.assertIn("critical: 1", body)
        detail9 = self.get_ok(f"/lifts/{self.pk('LP-9')}")
        self.assertIn("75.00% of chart", detail9)
        self.assertIn("above 75 percent", detail9)
        detail10 = self.get_ok(f"/lifts/{self.pk('LP-10')}")
        self.assertIn("75.00% of chart", detail10)
        self.assertNotIn("above 75 percent", detail10)
        self.assertNotIn("<b>critical</b>", detail10)


if __name__ == "__main__":
    unittest.main()
