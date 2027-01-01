"""Identical live lift plan under a new id refused.

Hand calculation first (today 2027-01-11): LP-14000 load 10 t
on chart 20 t at radius 15 m, threshold 75, planned
2027-01-12, operator Omar14000: 10/20 = 50.00% of chart,
live plans 1, critical 0. Resubmitting the identical plan as
LP-14000B (load written 10.0, radius 015, threshold 75.0)
must be refused naming LP-14000, live stays 1. A different
operator (Layla14000) is a different plan: live 2.
Withdrawing LP-14000 (entered twice14000) then re-recording
the identical plan as LP-14000D stands: live 2, withdrawn 1.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

PLAN = {
    "plan_id": "LP-14000",
    "site_id": "1",
    "crane": "TC-14000",
    "load_description": "Beam14000",
    "load_weight": "10",
    "weight_unit": "t",
    "weight_source": "Maker plate",
    "radius": "15",
    "radius_unit": "m",
    "chart_capacity": "20",
    "critical_threshold_percent": "75",
    "operator": "Omar14000",
    "planned_date": "2027-01-12",
    "notes": "Bay14000",
}


class LiftDuplicateWd14000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _ = self.post(
            "/sites",
            {
                "name": "Yard14000",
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
        self.assertTrue(status.startswith(("200", "303")), status)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def test_identical_live_plan_refused(self) -> None:
        status, _ = self.post("/lifts", dict(PLAN))
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertIn("Lift plans: 1", self.get("/lifts"))
        self.assertIn("50.00%", self.get("/lifts"))

        status, body = self.post(
            "/lifts",
            dict(
                PLAN,
                plan_id="LP-14000B",
                load_weight="10.0",
                radius="015",
                critical_threshold_percent="75.0",
            ),
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("LP-14000", body)
        self.assertIn("Lift plans: 1", self.get("/lifts"))

        status, _ = self.post(
            "/lifts", dict(PLAN, plan_id="LP-14000C", operator="Layla14000")
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertIn("Lift plans: 2", self.get("/lifts"))

        status, _ = self.post(
            "/lifts/1",
            {
                "form": "withdraw",
                "reason": "entered twice14000",
                "actor": "Mona14000",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertIn("Lift plans: 1", self.get("/lifts"))

        status, _ = self.post("/lifts", dict(PLAN, plan_id="LP-14000D"))
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertIn("Lift plans: 2", self.get("/lifts"))
