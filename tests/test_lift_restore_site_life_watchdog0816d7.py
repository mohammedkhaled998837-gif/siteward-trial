"""Lift plan restored after its site closed is refused.

Hand calculation first (today 2027-01-11): Alpha0816D7 opened
2026-12-01. LP-A0816D7 load 18 t on chart 24 t = 75.00% of
chart, planned 2027-01-09, live 1. Withdraw it, close
Alpha0816D7 2027-01-08 (a withdrawn plan does not block
closure), then restore: refused naming Alpha0816D7 and
2027-01-08, live 0, CSV status withdrawn. Control Beta0816D7
opened 2026-12-01: LP-B0816D7 same figures planned
2027-01-07; withdraw, close Beta0816D7 2027-01-08, restore
stands (inside site life): live 1, CSV status planned.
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


class LiftRestoreSiteLifeWatchdog0816d7Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0816D7", "Beta0816D7"):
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
                    "opened_date": "2026-12-01",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def plan(self, plan_id: str, site_id: str, planned: str) -> None:
        self.post_ok(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": site_id,
                "crane": "Mobile0816d7",
                "load_description": "Precast0816d7",
                "load_weight": "18",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "24",
                "critical_threshold_percent": "75",
                "operator": "Omar0816D7",
                "planned_date": planned,
                "notes": "",
            },
        )

    def transition(self, pk: int, form: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/lifts/{pk}",
            {
                "form": form,
                "reason": "entered twice0816d7",
                "actor": "Dana0816D7",
                "event_date": "2027-01-10",
            },
        )
        return str(status), str(body)

    def withdraw_close(self, pk: int, site_id: int) -> None:
        status, body = self.transition(pk, "withdraw")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0816d7"},
        )

    def csv_rows(self) -> dict[str, dict[str, str]]:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/lifts.csv"))))
        return {row["plan_id"]: row for row in rows}

    def test_restore_outside_site_life_refused(self) -> None:
        self.plan("LP-A0816D7", "1", "2027-01-09")
        self.withdraw_close(1, 1)
        status, body = self.transition(1, "restore")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0816D7", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lift_plans WHERE withdrawn=0"), [(0,)]
        )
        self.assertEqual(self.csv_rows()["LP-A0816D7"]["status"], "withdrawn")

        self.plan("LP-B0816D7", "2", "2027-01-07")
        self.withdraw_close(2, 2)
        status, body = self.transition(2, "restore")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lift_plans WHERE withdrawn=0"), [(1,)]
        )
        rows = self.csv_rows()
        self.assertEqual(rows["LP-B0816D7"]["status"], "planned")
        self.assertEqual(rows["LP-A0816D7"]["status"], "withdrawn")


if __name__ == "__main__":
    unittest.main()
