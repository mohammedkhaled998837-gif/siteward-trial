"""Excavation withdraw/restore history (wd9700).

Hand calculation first (today 2027-01-11):
- EX-9700 depth 6.5 ft, shoring, opened 2027-01-09; inspection
  2027-01-11 by Dana9700, safe to enter: status inspected today.
- Withdraw 2027-01-11 reason "entered twice9700" by Mona9700:
  status withdrawn naming that reason.
- Restore 2027-01-11 reason "trench confirmed9700" by Omar9700:
  status inspected today again, and the detail screen and the
  CSV correction_note still name both events with reason, actor
  and date; the CSV withdraw_reason is empty again.
- Withdraw again 2027-01-11 reason "wrong trench9700" by
  Layla9700: status withdrawn, CSV withdraw_reason names the
  standing reason, and correction_note names all three events.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationWithdrawHistoryWd9700Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Trench Site9700",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def csv_row(self) -> dict[str, str]:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/excavations.csv"))))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_withdraw_restore_history_stays_named(self) -> None:
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-9700",
                "site_id": "1",
                "location": "North trench9700",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-09",
                "notes": "",
            },
        )
        self.post_ok(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": "Dana9700",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        self.assertIn("inspected today", self.get_ok("/excavations/1"))

        self.post_ok(
            "/excavations/1",
            {
                "form": "withdraw",
                "reason": "entered twice9700",
                "actor": "Mona9700",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok("/excavations/1")
        self.assertIn("withdrawn", detail)
        self.assertIn("entered twice9700", detail)

        self.post_ok(
            "/excavations/1",
            {
                "form": "restore",
                "reason": "trench confirmed9700",
                "actor": "Omar9700",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok("/excavations/1")
        self.assertIn("inspected today", detail)
        for needle in (
            "entered twice9700",
            "Mona9700",
            "trench confirmed9700",
            "Omar9700",
        ):
            self.assertIn(needle, detail)
        row = self.csv_row()
        self.assertEqual(row["status"], "inspected today")
        self.assertEqual(row["withdraw_reason"], "")
        for needle in (
            "entered twice9700",
            "Mona9700",
            "trench confirmed9700",
            "Omar9700",
            "2027-01-11",
        ):
            self.assertIn(needle, row["correction_note"])

        self.post_ok(
            "/excavations/1",
            {
                "form": "withdraw",
                "reason": "wrong trench9700",
                "actor": "Layla9700",
                "event_date": "2027-01-11",
            },
        )
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        self.assertIn("wrong trench9700", row["withdraw_reason"])
        self.assertIn("Layla9700", row["withdraw_reason"])
        for needle in (
            "entered twice9700",
            "trench confirmed9700",
            "wrong trench9700",
        ):
            self.assertIn(needle, row["correction_note"])


if __name__ == "__main__":
    unittest.main()
