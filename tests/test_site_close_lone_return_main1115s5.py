"""Closing a site over an unreturned lone worker is refused.

Hand calculation first (today 2027-01-11): Alpha1115S5 opened
2026-12-01. Ann1115S5 lone shift 2027-01-07 08:00-16:00,
interval 60, one check-in 2027-01-07T09:00, no return recorded.
Closing Alpha1115S5 on 2027-01-08 is refused naming Ann1115S5;
the site stays open and check-ins stay 1. Recording the return
2027-01-07T16:00 stands, and closing 2027-01-08 then stands.
Beta1115S5: Omar1115S5 shift 2027-01-07, return recorded
2027-01-09T10:00. Closing Beta1115S5 on 2027-01-08 is refused
naming the 2027-01-09 lone return; closing on 2027-01-09 stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteCloseLoneReturnMain1115S5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES"
            "(1,'Alpha1115S5','2026-12-01'),(2,'Beta1115S5','2026-12-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'W1115S5A','Ann1115S5',1,'2026-06-01'),"
            "(2,'W1115S5B','Omar1115S5',2,'2026-06-01')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))

    def shift(self, worker: str, site: str) -> int:
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": worker,
                "site_id": site,
                "work_date": "2027-01-07",
                "start_time": "08:00",
                "end_time": "16:00",
                "interval_minutes": "60",
                "contact_name": "Nadia1115S5",
                "location": "North gate",
                "task": "Gate watch",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM lone_worker_shifts")[0][0])

    def close(self, site: int, day: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/sites/{site}/close",
            {"closed_date": day, "closure_reason": "Work finished"},
        )
        return status, body

    def test_close_over_unreturned_lone_worker_refused(self) -> None:
        shift = self.shift("1", "1")
        self.post_ok(
            f"/lone-workers/{shift}/check-in",
            {
                "checked_at": "2027-01-07T09:00",
                "method": "phone",
                "taken_by": "Nadia1115S5",
                "note": "",
            },
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(1,)])

        status, body = self.close(1, "2027-01-08")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("Ann1115S5", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(1,)])

        self.post_ok(
            f"/lone-workers/{shift}/close",
            {"returned_at": "2027-01-07T16:00", "reason": "Back at base"},
        )
        status, _body = self.close(1, "2027-01-08")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-08",)],
        )

    def test_close_before_recorded_lone_return_refused(self) -> None:
        shift = self.shift("2", "2")
        self.post_ok(
            f"/lone-workers/{shift}/close",
            {"returned_at": "2027-01-09T10:00", "reason": "Found safe"},
        )
        status, body = self.close(2, "2027-01-08")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("lone return 2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])

        status, _body = self.close(2, "2027-01-09")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=2"),
            [("2027-01-09",)],
        )


if __name__ == "__main__":
    unittest.main()
