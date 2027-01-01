"""Lift plan planned outside its site's life is refused by name.

Hand calculation first (today 2027-01-11): Alpha115000 opened
2026-12-01 and closed 2027-01-08. LP-115000 planned
2027-01-07, load 18 t of 24 t chart = 75.00%, stands (live 1).
A plan planned 2027-01-09 is after closure: refused naming
Alpha115000 and 2027-01-08, live stays 1. Beta115000 opened
2027-01-05: a plan planned 2027-01-04 is refused naming
Beta115000 and 2027-01-05; LP-115002 planned 2027-01-09 stands
(live 2). Closing Beta115000 at 2027-01-08 would strand
LP-115002, so closure is refused naming the lift plan and
2027-01-09 and Beta115000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftSiteLifeWd115000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha115000", "2026-12-01"),
            ("Beta115000", "2027-01-05"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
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

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def plan(self, plan_id: str, site_id: str, planned: str) -> dict[str, str]:
        return {
            "plan_id": plan_id,
            "site_id": site_id,
            "crane": "Mobile crane115000",
            "load_description": "Precast beam115000",
            "load_weight": "18",
            "weight_unit": "t",
            "weight_source": "Maker plate",
            "radius": "20",
            "radius_unit": "m",
            "chart_capacity": "24",
            "critical_threshold_percent": "75",
            "operator": "Omar115000",
            "planned_date": planned,
            "notes": "",
        }

    def test_lift_plan_outside_site_life_refused(self) -> None:
        self.post_ok("/lifts", self.plan("LP-115000", "1", "2027-01-07"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished115000"},
        )
        self.refused(
            "/lifts",
            self.plan("LP-115001", "1", "2027-01-09"),
            "Alpha115000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lift_plans WHERE withdrawn=0"), [(1,)]
        )
        self.refused(
            "/lifts",
            self.plan("LP-115003", "2", "2027-01-04"),
            "Beta115000",
            "2027-01-05",
        )
        self.post_ok("/lifts", self.plan("LP-115002", "2", "2027-01-09"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lift_plans WHERE withdrawn=0"), [(2,)]
        )
        self.refused(
            "/lifts/2",
            {
                "form": "correct",
                "load_weight": "18",
                "chart_capacity": "24",
                "planned_date": "2027-01-04",
                "reason": "weather115000",
                "actor": "Dina115000",
                "event_date": "2027-01-11",
            },
            "Beta115000",
            "2027-01-05",
        )
        self.assertEqual(
            self.sql("SELECT planned_date FROM lift_plans WHERE id=2"),
            [("2027-01-09",)],
        )
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished115000"},
            "lift plan",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
