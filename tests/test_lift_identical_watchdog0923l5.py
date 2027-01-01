"""Lift corrected or restored into an identical standing lift.

Hand calculation first (today 2027-01-11): site Alpha0923L5
opened 2026-12-01. LP-A0923L5 load 10 t on chart 20 t at radius
20 m, threshold 75, operator Mona0923L5, planned 2027-01-12 ->
10/20 = 50.00% of chart, live 1. LP-B0923L5 identical except
operator Omar0923L5 is a different plan: live 2. Correcting B's
operator to Mona0923L5 (or the respelling mona0923l5) would make
two standing plans identical, so it is refused naming LP-A0923L5;
operator stays Omar0923L5, correction_note empty, live 2.
Correcting B to Petra0923L5 stands. LP-C0923L5 identical to A
except load 12 t (12/20 = 60.00%): live 3; correcting C's load
12 -> 10 is refused naming LP-A0923L5, load stays 12. Withdrawing
A (live 2) and re-recording it as LP-D0923L5 stands (live 3, a
withdrawn plan does not block); restoring A is then refused
naming LP-D0923L5, A stays withdrawn, live 3, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftIdenticalWatchdog0923L5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0923L5",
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
            "plan_id": "LP-A0923L5",
            "site_id": "1",
            "crane": "Mobile0923L5",
            "load_description": "Beam0923L5",
            "load_weight": "10",
            "weight_unit": "t",
            "weight_source": "Maker plate0923L5",
            "radius": "20",
            "radius_unit": "m",
            "chart_capacity": "20",
            "critical_threshold_percent": "75",
            "operator": "Mona0923L5",
            "planned_date": "2027-01-12",
            "notes": "North bay0923L5",
        }
        base.update(over)
        return base

    def pk(self, plan_id: str) -> int:
        return int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id=?", (plan_id,))[0][0]
        )

    def live(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM lift_plans WHERE withdrawn=0")[0][0])

    def test_correct_and_restore_into_identical_refused(self) -> None:
        status, _h, body = self.c.post("/lifts", self.fields())
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 1)
        status, _h, body = self.c.post(
            "/lifts", self.fields(plan_id="LP-B0923L5", operator="Omar0923L5")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 2)
        b_pk = self.pk("LP-B0923L5")

        for operator in ("Mona0923L5", "mona0923l5"):
            status, _h, body = self.c.post(
                f"/lifts/{b_pk}",
                {
                    "form": "correct_operator",
                    "operator": operator,
                    "reason": "name misspelled0923l5",
                    "actor": "Lead0923L5",
                    "event_date": "2027-01-11",
                },
            )
            self.assertIn("LP-A0923L5", body)
            self.assertIn("already recorded", body)
            row = self.sql(
                "SELECT operator, correction_note FROM lift_plans WHERE id=?",
                (b_pk,),
            )[0]
            self.assertEqual(row, ("Omar0923L5", ""))
            self.assertEqual(self.live(), 2)

        # Control: a different operator stands.
        status, _h, body = self.c.post(
            f"/lifts/{b_pk}",
            {
                "form": "correct_operator",
                "operator": "Petra0923L5",
                "reason": "name misspelled0923l5",
                "actor": "Lead0923L5",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 2)

        # Load correction door.
        status, _h, body = self.c.post(
            "/lifts", self.fields(plan_id="LP-C0923L5", load_weight="12")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 3)
        c_pk = self.pk("LP-C0923L5")
        status, _h, body = self.c.post(
            f"/lifts/{c_pk}",
            {
                "form": "correct",
                "load_weight": "10",
                "chart_capacity": "20",
                "planned_date": "2027-01-12",
                "reason": "load reweighed0923l5",
                "actor": "Lead0923L5",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("LP-A0923L5", body)
        self.assertIn("already recorded", body)
        row = self.sql(
            "SELECT load_weight, correction_note FROM lift_plans WHERE id=?",
            (c_pk,),
        )[0]
        self.assertEqual(row, ("12", ""))
        self.assertEqual(self.live(), 3)

        # Restore door.
        a_pk = self.pk("LP-A0923L5")
        status, _h, body = self.c.post(
            f"/lifts/{a_pk}",
            {
                "form": "withdraw",
                "actor": "Lead0923L5",
                "event_date": "2027-01-11",
                "reason": "entered twice0923l5",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 2)
        status, _h, body = self.c.post("/lifts", self.fields(plan_id="LP-D0923L5"))
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 3)
        status, _h, body = self.c.post(
            f"/lifts/{a_pk}",
            {
                "form": "restore",
                "actor": "Lead0923L5",
                "event_date": "2027-01-11",
                "reason": "withdrawn by mistake0923l5",
            },
        )
        self.assertIn("LP-D0923L5", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.live(), 3)
        withdrawn = int(
            self.sql("SELECT COUNT(*) FROM lift_plans WHERE withdrawn=1")[0][0]
        )
        self.assertEqual(withdrawn, 1)
