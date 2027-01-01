"""Drill muster missing stays named on Today until accounted.

Hand first (today 2027-01-11): DR-2423 on 2027-01-08, expected 5,
accounted 3, missing 2 (Sara2423 Gate A, Omar2423 Gate B).
DR2-2423 on 2027-01-10, expected 2, accounted 2, missing 0, absent.
Accounting for Sara2423 leaves Omar2423 named; accounting for
Omar2423 clears the card.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillMusterMissingWd2423Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Muster Yard2423",
                "street_address": "4 Alarm Way",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def drill(self, drill_id: str, when: str, expected: str, accounted: str) -> int:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": "1",
                "drill_date": when,
                "kind": "fire",
                "conducted_by": "Mona2423",
                "scenario": "Workshop fire2423",
                "assembly_point": "Gate A",
                "evacuation_seconds": "180",
                "expected_headcount": expected,
                "accounted_headcount": accounted,
                "cadence_days": "90",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM emergency_drills WHERE drill_id=?", (drill_id,))[
                0
            ][0]
        )

    def muster(self, pk: int, person: str, point: str, status: str) -> None:
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "muster",
                "person_name": person,
                "muster_point": point,
                "status": status,
                "counted_by": "Warden2423",
                "counted_at": "09:42",
            },
        )

    def account(self, pk: int, person: str) -> None:
        entry = int(
            self.sql("SELECT id FROM drill_muster WHERE person_name=?", (person,))[0][0]
        )
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "muster_correct",
                "entry_id": str(entry),
                "status": "accounted",
                "reason": "Found2423",
                "actor": "Mona2423",
                "event_date": "2027-01-11",
            },
        )

    def test_missing_named_on_today_until_accounted(self) -> None:
        pk = self.drill("DR-2423", "2027-01-08", "5", "3")
        pk2 = self.drill("DR2-2423", "2027-01-10", "2", "2")
        for person, point, status in (
            ("Ann2423", "Gate A", "accounted"),
            ("Bob2423", "Gate A", "accounted"),
            ("Dee2423", "Gate B", "accounted"),
            ("Sara2423", "Gate A", "missing"),
            ("Omar2423", "Gate B", "missing"),
        ):
            self.muster(pk, person, point, status)
        self.muster(pk2, "Eli2423", "Gate A", "accounted")
        self.muster(pk2, "Fay2423", "Gate A", "accounted")

        home = self.get_ok("/")
        self.assertIn("Drill muster missing", home)
        self.assertIn("DR-2423", home)
        self.assertIn("Muster Yard2423", home)
        self.assertIn("2027-01-08", home)
        self.assertIn("expected 5", home)
        self.assertIn("accounted 3", home)
        self.assertIn("missing 2", home)
        self.assertIn("Sara2423", home)
        self.assertIn("Omar2423", home)
        self.assertNotIn("DR2-2423", home.split("Drill muster missing")[1])

        # Reopening the program keeps them named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        home = self.get_ok("/")
        self.assertIn("Sara2423", home)
        self.assertIn("Omar2423", home)

        self.account(pk, "Sara2423")
        home = self.get_ok("/")
        card = home.split("Drill muster missing")[1]
        self.assertIn("Omar2423", card)
        self.assertNotIn("Sara2423", card)

        self.account(pk, "Omar2423")
        home = self.get_ok("/")
        self.assertNotIn("Sara2423", home)
        self.assertNotIn("Omar2423", home)
        # Totals still say accounted 3 of 5, so the drill stays
        # named until the headcount is corrected on its screen.
        self.assertIn("DR-2423", home.split("Drill muster missing")[1])
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "correct",
                "evacuation_seconds": "180",
                "expected_headcount": "5",
                "accounted_headcount": "5",
                "reason": "Both found2423",
                "actor": "Mona2423",
                "event_date": "2027-01-11",
            },
        )
        home = self.get_ok("/")
        self.assertNotIn("DR-2423", home.split("Drill muster missing")[1])
