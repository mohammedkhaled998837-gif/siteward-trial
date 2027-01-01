"""Lone shift withdraw and restore stay in the shift history.

Hand calculation first (today 2027-01-11):
- Ann9100 alone 2027-01-10 08:00-12:00, entered interval 60
  minutes, slots due 09:00, 10:00, 11:00, 12:00; 08:55 check-in
  meets 09:00, so met 1, missed 3.
- Withdraw (entered twice9100, 2027-01-11): detail reads withdrawn
  with the reason named, CSV has 0 rows for the shift.
- Restore (roster confirmed9100, 2027-01-11): back once, CSV
  4 rows met/missed/missed/missed, and the detail screen and CSV
  correction note name both events with reason and date.
- Withdraw again (wrong worker9100): CSV 0 rows and all three
  events stay named on the detail screen.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneWithdrawHistoryWd9100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha9100','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A9100','Ann9100',1,'2026-06-01')"
        )
        conn.commit()
        conn.close()
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": "1",
                "site_id": "1",
                "work_date": "2027-01-10",
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadia9100",
                "location": "Gate9100",
                "task": "Gate watch9100",
            },
        )
        conn = sqlite3.connect(self.db)
        self.shift_id = conn.execute("SELECT id FROM lone_worker_shifts").fetchone()[0]
        conn.close()
        self.post_ok(
            f"/lone-workers/{self.shift_id}/check-in",
            {
                "checked_at": "2027-01-10T08:55",
                "method": "phone9100",
                "taken_by": "Nadia9100",
                "note": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return body

    def csv_rows(self) -> list[dict[str, str]]:
        return list(
            csv.DictReader(
                io.StringIO(self.get("/lone-workers.csv?as_of=2027-01-11T09:00"))
            )
        )

    def test_withdraw_restore_history_kept(self) -> None:
        rows = self.csv_rows()
        self.assertEqual(
            [r["status"] for r in rows], ["met", "missed", "missed", "missed"]
        )
        self.post_ok(
            f"/lone-workers/{self.shift_id}/withdraw",
            {"reason": "entered twice9100"},
        )
        detail = self.get(f"/lone-workers/{self.shift_id}")
        self.assertIn("withdrawn", detail)
        self.assertIn("entered twice9100", detail)
        self.assertEqual(self.csv_rows(), [])

        self.post_ok(
            f"/lone-workers/{self.shift_id}/restore",
            {"reason": "roster confirmed9100"},
        )
        detail = self.get(f"/lone-workers/{self.shift_id}")
        self.assertIn("entered twice9100", detail)
        self.assertIn("roster confirmed9100", detail)
        self.assertIn("2027-01-11", detail)
        rows = self.csv_rows()
        self.assertEqual(
            [r["status"] for r in rows], ["met", "missed", "missed", "missed"]
        )
        for row in rows:
            history = row["correction_note"]
            self.assertIn("entered twice9100", history)
            self.assertIn("roster confirmed9100", history)
            self.assertIn("2027-01-11", history)

        self.post_ok(
            f"/lone-workers/{self.shift_id}/withdraw",
            {"reason": "wrong worker9100"},
        )
        detail = self.get(f"/lone-workers/{self.shift_id}")
        self.assertIn("entered twice9100", detail)
        self.assertIn("roster confirmed9100", detail)
        self.assertIn("wrong worker9100", detail)
        self.assertEqual(self.csv_rows(), [])


if __name__ == "__main__":
    unittest.main()
