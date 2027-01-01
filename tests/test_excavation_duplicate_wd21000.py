"""Identical live excavation under a new id refused.

Hand calculation first (today 2027-01-11):
- EX-21000 site 1, North trench21000, depth 6.5, shoring,
  hydraulic shores21000, opened 2027-01-09, notes
  morning21000: live 1, never inspected 1.
- Resubmitting it as EX-21000B (location respelled, depth
  6.50) is refused naming EX-21000; live stays 1.
- A different location South trench21000 (EX-21000D) is
  accepted: live 2. Correcting it to North trench21000,
  making it identical, is refused naming EX-21000.
- After withdrawing EX-21000, re-recording the identical
  excavation as EX-21000C stands (withdrawn does not
  block): live 2, withdrawn 1. Restoring EX-21000 is then
  refused naming EX-21000C; live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Wd21000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Trench Site21000",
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

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "excavation_id": "EX-21000",
            "site_id": "1",
            "location": "North trench21000",
            "depth_feet": "6.5",
            "protective_system": "shoring",
            "system_detail": "hydraulic shores21000",
            "opened_date": "2027-01-09",
            "notes": "morning21000",
        }
        fields.update(over)
        status, _h, body = self.c.post("/excavations", fields)
        return str(status), str(body)

    def counts(self) -> tuple[int, int]:
        live = self.sql("SELECT COUNT(*) FROM excavations WHERE withdrawn=0")[0][0]
        gone = self.sql("SELECT COUNT(*) FROM excavations WHERE withdrawn=1")[0][0]
        return int(live), int(gone)

    def test_identical_live_excavation_refused(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 0))

        status, body = self.create(
            excavation_id="EX-21000B",
            location=" north  TRENCH21000 ",
            depth_feet="6.50",
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("EX-21000", body)
        self.assertIn("already", body)
        self.assertEqual(self.counts(), (1, 0))

        status, _body = self.create(
            excavation_id="EX-21000D", location="South trench21000"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 0))

        status, _h, body = self.c.post(
            "/excavations/2",
            {
                "form": "correct",
                "location": "North trench21000",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores21000",
                "reason": "wrong side21000",
                "actor": "Mona21000",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(str(status).startswith("200"), (status, str(body)[-400:]))
        self.assertIn("EX-21000", str(body))
        self.assertEqual(self.counts(), (2, 0))

        self.post_ok(
            "/excavations/1",
            {
                "form": "withdraw",
                "reason": "entered twice21000",
                "actor": "Mona21000",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.counts(), (1, 1))

        status, _body = self.create(excavation_id="EX-21000C")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 1))

        status, _h, body = self.c.post(
            "/excavations/1",
            {
                "form": "restore",
                "reason": "sheet confirmed21000",
                "actor": "Omar21000",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(str(status).startswith("200"), (status, str(body)[-400:]))
        self.assertIn("EX-21000C", str(body))
        self.assertEqual(self.counts(), (2, 1))
