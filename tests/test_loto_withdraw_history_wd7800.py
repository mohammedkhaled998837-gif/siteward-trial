"""Lockout withdraw/restore history stays named (wd7800).

Hand calculation first (today 2027-01-11):
- LO-7800 lock on Pump P-7800, electrical, MCC disconnect
  D7800, applied by Amal7800 2027-01-11 08:00. Check as of
  12:00: still locked 1, age 240 minutes.
- Withdraw (entered-twice7800, Mona7800): still locked 0,
  detail withdrawn with the reason named.
- Restore (lock-confirmed7800, Omar7800): still locked 1
  once, age 240, and the detail page and CSV correction_note
  name both events with reasons and actors.
- Second withdraw (wrong-pump7800, Mona7800): withdrawn
  again, all three events stay named on detail and in CSV,
  and CSV withdraw_reason names wrong-pump7800.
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


class LotoWithdrawHistoryWd7800Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Energy Site7800",
                "street_address": "1 Energy Way",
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

    def csv_row(self) -> dict[str, str]:
        status, _h, body = self.c.request("GET", "/loto.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_withdraw_restore_history_kept(self) -> None:
        self.post_ok(
            "/loto",
            {
                "lock_id": "LO-7800",
                "site_id": "1",
                "equipment": "Pump P-7800",
                "energy_source": "electrical 480V as entered",
                "isolation_point": "MCC disconnect D7800",
                "device_kind": "lock",
                "applied_by": "Amal7800",
                "applied_at": "2027-01-11 08:00",
                "work_task": "Replace seal7800",
                "notes": "",
            },
        )
        pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO-7800'")[0][0]
        body = self.post_ok("/loto", {"form": "check", "as_of": "2027-01-11 12:00"})
        self.assertIn("still locked: 1", body)
        self.assertIn("240 minutes", body)

        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "withdraw",
                "reason": "entered-twice7800",
                "actor": "Mona7800",
                "event_date": "2027-01-11",
            },
        )
        body = self.post_ok("/loto", {"form": "check", "as_of": "2027-01-11 12:00"})
        self.assertIn("still locked: 0", body)
        detail = self.get_ok(f"/loto/{pk}")
        self.assertIn("withdrawn", detail)
        self.assertIn("entered-twice7800", detail)
        self.assertIn("Mona7800", detail)

        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "restore",
                "reason": "lock-confirmed7800",
                "actor": "Omar7800",
                "event_date": "2027-01-11",
            },
        )
        body = self.post_ok("/loto", {"form": "check", "as_of": "2027-01-11 12:00"})
        self.assertIn("still locked: 1", body)
        self.assertIn("240 minutes", body)
        detail = self.get_ok(f"/loto/{pk}")
        self.assertIn("entered-twice7800", detail)
        self.assertIn("Mona7800", detail)
        self.assertIn("lock-confirmed7800", detail)
        self.assertIn("Omar7800", detail)
        row = self.csv_row()
        self.assertEqual(row["status"], "still locked")
        self.assertIn("entered-twice7800", row["correction_note"])
        self.assertIn("Mona7800", row["correction_note"])
        self.assertIn("lock-confirmed7800", row["correction_note"])
        self.assertIn("Omar7800", row["correction_note"])

        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "withdraw",
                "reason": "wrong-pump7800",
                "actor": "Mona7800",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/loto/{pk}")
        for needle in (
            "entered-twice7800",
            "lock-confirmed7800",
            "wrong-pump7800",
            "Mona7800",
            "Omar7800",
        ):
            self.assertIn(needle, detail)
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        self.assertIn("wrong-pump7800", row["withdraw_reason"])
        for needle in (
            "entered-twice7800",
            "lock-confirmed7800",
            "wrong-pump7800",
        ):
            self.assertIn(needle, row["correction_note"])


if __name__ == "__main__":
    unittest.main()
