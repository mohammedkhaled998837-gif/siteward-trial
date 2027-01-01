"""Identical live GFCI item under a new ID refused.

Hand calculation first (today 2027-01-11):
- GF-29000 site 1, Bay29000, panel29000, gfci, fixed yes,
  Mona29000, in service 2027-01-04, interval 1 month,
  notes morning29000: live 1, never tested 1, due 2027-02-04.
- Resubmitting GF-29000B identical (location respelled,
  interval 01) is refused naming GF-29000; live stays 1.
- Different location South29000 GF-29000D: live 2.
  Correcting its location to Bay29000 is refused naming
  GF-29000; live stays 2.
- Withdraw GF-29000, re-record identical GF-29000C:
  live 2, withdrawn 1. Restoring GF-29000 is refused
  naming GF-29000C; live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciItemDuplicateWd29000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard29000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "item_id": "GF-29000",
            "site_id": "1",
            "location": "Bay29000",
            "description": "panel29000",
            "protection_kind": "gfci",
            "fixed_not_exposed": "yes",
            "competent_person": "Mona29000",
            "in_service_date": "2027-01-04",
            "test_interval_months": "1",
            "notes": "morning29000",
        }
        fields.update(over)
        status, _h, body = self.c.post("/gfci", fields)
        return str(status), str(body)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def counts(self) -> tuple[int, int]:
        live = int(self.sql("SELECT COUNT(*) FROM gfci_items WHERE withdrawn=0")[0][0])
        withdrawn = int(
            self.sql("SELECT COUNT(*) FROM gfci_items WHERE withdrawn=1")[0][0]
        )
        return live, withdrawn

    def pk(self, item_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM gfci_items WHERE item_id='{item_id}'")[0][0]
        )

    def test_identical_live_item_refused_counts_stand(self) -> None:
        self.assertEqual(self.counts(), (1, 0))

        status, body = self.create(
            item_id="GF-29000B", location=" bay29000 ", test_interval_months="01"
        )
        self.assertIn("GF-29000", body)
        self.assertIn("already", body)
        self.assertEqual(self.counts(), (1, 0))

        status, _body = self.create(item_id="GF-29000D", location="South29000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 0))

        status, _h, body = self.c.post(
            f"/gfci/{self.pk('GF-29000D')}",
            {
                "form": "correct",
                "location": "Bay29000",
                "description": "panel29000",
                "competent_person": "Mona29000",
                "test_interval_months": "1",
                "reason": "moved29000",
                "actor": "Lead29000",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("GF-29000", str(body))
        self.assertEqual(self.counts(), (2, 0))
        self.assertEqual(
            self.sql("SELECT location FROM gfci_items WHERE item_id='GF-29000D'"),
            [("South29000",)],
        )

        self.post_ok(
            f"/gfci/{self.pk('GF-29000')}",
            {
                "form": "withdraw",
                "reason": "entered twice29000",
                "actor": "Lead29000",
                "event_date": "2027-01-11",
            },
        )
        status, _body = self.create(item_id="GF-29000C")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 1))

        status, _h, body = self.c.post(
            f"/gfci/{self.pk('GF-29000')}",
            {
                "form": "restore",
                "reason": "sheet confirmed29000",
                "actor": "Lead29000",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("GF-29000C", str(body))
        self.assertEqual(self.counts(), (2, 1))
