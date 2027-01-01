"""Respelled record ID refused at the shared duplicate door.

Hand calculation first (today 2027-01-11):
- GFCI item "GF 41300", Bay41300, panel41300, gfci, fixed yes,
  Mona41300, in service 2027-01-04, interval 1 month: live 1,
  due 2027-02-04.
- A different item at South41300 submitted as "gf  41300"
  (lowercase, double space) is refused naming "GF 41300";
  live stays 1. The location differs, so only the shared ID
  guard can refuse it.
- "GF 41301" at South41300 stands: live 2.
- Second register, same shared door: first-aid kit "FA 41300"
  placed 2027-01-04, interval 7: kits 1. Another kit elsewhere
  submitted as "fa  41300" is refused naming "FA 41300";
  kits stay 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DuplicateIdRespelledWd41300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard41300",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _body = self.create_gfci()
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def create_gfci(self, **over: str) -> tuple[str, str]:
        fields = {
            "item_id": "GF 41300",
            "site_id": "1",
            "location": "Bay41300",
            "description": "panel41300",
            "protection_kind": "gfci",
            "fixed_not_exposed": "yes",
            "competent_person": "Mona41300",
            "in_service_date": "2027-01-04",
            "test_interval_months": "1",
            "notes": "morning41300",
        }
        fields.update(over)
        status, _h, body = self.c.post("/gfci", fields)
        return str(status), str(body)

    def create_kit(self, **over: str) -> tuple[str, str]:
        fields = {
            "kit_id": "FA 41300",
            "site_id": "1",
            "location": "Office41300",
            "contents": "bandages41300",
            "responsible": "Mona41300",
            "placed_date": "2027-01-04",
            "check_interval_days": "7",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/first-aid", fields)
        return str(status), str(body)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def count(self, table: str) -> int:
        return int(self.sql(f"SELECT COUNT(*) FROM {table}")[0][0])

    def test_respelled_id_refused_counts_stand(self) -> None:
        self.assertEqual(self.count("gfci_items"), 1)

        status, body = self.create_gfci(
            item_id="gf  41300", location="South41300", description="panel41300 south"
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("GF 41300", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.count("gfci_items"), 1)

        status, _body = self.create_gfci(
            item_id="GF 41301", location="South41300", description="panel41300 south"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count("gfci_items"), 2)

        status, _body = self.create_kit()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count("first_aid_kits"), 1)

        status, body = self.create_kit(
            kit_id="fa  41300", location="Gate41300", contents="gloves41300"
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("FA 41300", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.count("first_aid_kits"), 1)
