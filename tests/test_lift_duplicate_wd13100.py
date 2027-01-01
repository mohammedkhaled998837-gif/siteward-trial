"""Identical live lift plan resubmitted under a new id.

Hand calculation first (today 2027-01-11): LP-13100 load 10 t
on chart capacity 20 t at radius 20 m, threshold 75, planned
2027-01-12 -> 10/20 = 50.00% of chart, not critical, live
plans 1. Resubmitting the identical plan as LP-13100B (load
typed 10.0, radius typed 020) is the same lift entered twice:
refused naming LP-13100, live stays 1. A different plan the
same day (operator Omar13101) is accepted: live 2. After
withdrawing LP-13100, re-recording the identical plan as
LP-13100C is accepted because a withdrawn plan does not
block: live 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftDuplicateWd13100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Week Site13100",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def fields(self, **over: str) -> dict[str, str]:
        base = {
            "plan_id": "LP-13100",
            "site_id": "1",
            "crane": "Mobile crane 13100",
            "load_description": "Precast beam13100",
            "load_weight": "10",
            "weight_unit": "t",
            "weight_source": "Maker plate13100",
            "radius": "20",
            "radius_unit": "m",
            "chart_capacity": "20",
            "critical_threshold_percent": "75",
            "operator": "Omar13100",
            "planned_date": "2027-01-12",
            "notes": "North bay13100",
        }
        base.update(over)
        return base

    def live(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM lift_plans WHERE withdrawn=0")[0][0])

    def test_identical_live_plan_refused_counts_stand(self) -> None:
        status, _h, body = self.c.post("/lifts", self.fields())
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 1)
        status, _h, body = self.c.request("GET", "/lifts")
        self.assertIn("Lift plans: 1", body)
        self.assertIn("50.00%", body)

        # Identical resubmit under a new id: refused by name.
        status, _h, body = self.c.post(
            "/lifts",
            self.fields(plan_id="LP-13100B", load_weight="10.0", radius="020"),
        )
        self.assertIn("LP-13100", body)
        self.assertIn("never recorded twice", body)
        self.assertEqual(self.live(), 1)

        # A different plan the same day stands.
        status, _h, body = self.c.post(
            "/lifts", self.fields(plan_id="LP-13101", operator="Omar13101")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 2)

        # Withdrawn does not block re-recording the identical plan.
        pk = int(self.sql("SELECT id FROM lift_plans WHERE plan_id='LP-13100'")[0][0])
        status, _h, body = self.c.post(
            f"/lifts/{pk}",
            {
                "form": "withdraw",
                "actor": "Mona13100",
                "event_date": "2027-01-11",
                "reason": "entered twice13100",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 1)
        status, _h, body = self.c.post("/lifts", self.fields(plan_id="LP-13100C"))
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 2)
        withdrawn = int(
            self.sql("SELECT COUNT(*) FROM lift_plans WHERE withdrawn=1")[0][0]
        )
        self.assertEqual(withdrawn, 1)
