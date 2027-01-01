"""Visitor entry withdraw and restore stay in the entry history.

Hand calculation first (today 2027-01-11):
- V-8300 Amal8300 in 08:00, host Nadia8300, expected out 12:00:
  check 13:00 on site 1, overdue 1.
- Withdraw (entered twice8300, Mona8300, 2027-01-11): on site 0,
  overdue 0, status withdrawn with the reason named.
- Restore (gate log confirmed8300, Omar8300, 2027-01-11): back on
  site 1, overdue 1, counted once; the detail screen and the
  visitors CSV correction note name both events with reason,
  actor and date.
- Withdraw again (wrong gate8300, Mona8300): on site 0 and all
  three events stay named.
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


class VisitorWithdrawHistoryWd8300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Gate Site8300",
                "street_address": "1 Gate Way",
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

    def check_counts(self, on_site: int, overdue: int) -> None:
        body = self.post_ok("/visitors", {"form": "check", "as_of": "2027-01-11 13:00"})
        self.assertIn(f"on site: {on_site}", body)
        self.assertIn(f"overdue on site: {overdue}", body)

    def test_withdraw_restore_history_kept(self) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": "V-8300",
                "site_id": "1",
                "person_name": "Amal8300",
                "kind": "visitor",
                "company": "Acme8300",
                "host": "Nadia8300",
                "purpose": "Delivery8300",
                "entry_at": "2027-01-11 08:00",
                "expected_departure": "2027-01-11 12:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina8300",
                "notes": "",
            },
        )
        self.check_counts(1, 1)
        pk = self.sql("SELECT id FROM visitor_entries WHERE entry_id='V-8300'")[0][0]

        self.post_ok(
            f"/visitors/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice8300",
                "actor": "Mona8300",
                "event_date": "2027-01-11",
            },
        )
        self.check_counts(0, 0)
        _status, _h, body = self.c.request("GET", f"/visitors/{pk}")
        self.assertIn("withdrawn", body)
        self.assertIn("entered twice8300", body)

        self.post_ok(
            f"/visitors/{pk}",
            {
                "form": "restore",
                "reason": "gate log confirmed8300",
                "actor": "Omar8300",
                "event_date": "2027-01-11",
            },
        )
        self.check_counts(1, 1)
        _status, _h, body = self.c.request("GET", f"/visitors/{pk}")
        self.assertIn("on site", body)
        self.assertIn("entered twice8300", body)
        self.assertIn("Mona8300", body)
        self.assertIn("gate log confirmed8300", body)
        self.assertIn("Omar8300", body)

        _status, _h, body = self.c.request("GET", "/visitors.csv")
        rows = list(csv.DictReader(io.StringIO(body)))
        row = next(r for r in rows if r["entry_id"] == "V-8300")
        self.assertEqual(row["status"], "on site")
        self.assertIn("entered twice8300", row["correction_note"])
        self.assertIn("Mona8300", row["correction_note"])
        self.assertIn("gate log confirmed8300", row["correction_note"])
        self.assertIn("Omar8300", row["correction_note"])

        self.post_ok(
            f"/visitors/{pk}",
            {
                "form": "withdraw",
                "reason": "wrong gate8300",
                "actor": "Mona8300",
                "event_date": "2027-01-11",
            },
        )
        self.check_counts(0, 0)
        _status, _h, body = self.c.request("GET", f"/visitors/{pk}")
        self.assertIn("entered twice8300", body)
        self.assertIn("gate log confirmed8300", body)
        self.assertIn("wrong gate8300", body)


if __name__ == "__main__":
    unittest.main()
