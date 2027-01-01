"""Lone shift restore rechecks check-in and return site life.

Hand first (today 2027-01-11): Alpha1540S24 opened 2026-12-01.
Sara1540S24 alone 2027-01-07 08:00-16:00, check-in
2027-01-09T09:00, returned 2027-01-09T10:00. The shift is
withdrawn, Alpha1540S24 closes 2027-01-08 (a withdrawn shift does
not block closure), and restoring is refused naming the lone
return/check-in and 2027-01-08: live shifts stay 0. Gamma1540S24
same with a check-in only on 2027-01-09 and no return: restore
refused naming the lone check-in, live shifts stay 0. Control
Beta1540S24: Omar1540S24 alone 2027-01-07, check-in
2027-01-07T09:00, returned 2027-01-08T10:00, withdrawn, site
closes 2027-01-08, restore stands: live shifts 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneRestoreReturnSiteLifeWatchdog1540S24Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1540S24", "Beta1540S24", "Gamma1540S24"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'S1540S24','Sara1540S24',1,'2026-06-01'),"
            "(2,'O1540S24','Omar1540S24',2,'2026-06-01'),"
            "(3,'G1540S24','Gina1540S24',3,'2026-06-01')"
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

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
                "contact_name": "Nadia1540S24",
                "location": "Gate1540S24",
                "task": "Gate watch1540S24",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM lone_worker_shifts")[0][0])

    def checkin(self, shift: int, at: str) -> None:
        self.post_ok(
            f"/lone-workers/{shift}/check-in",
            {
                "checked_at": at,
                "method": "phone",
                "taken_by": "Nadia1540S24",
                "note": "",
            },
        )

    def withdraw_close_restore(self, shift: int, site: int) -> tuple[str, str]:
        self.post_ok(f"/lone-workers/{shift}/withdraw", {"reason": "entered twice"})
        self.post_ok(
            f"/sites/{site}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished"},
        )
        status, _h, body = self.c.post(
            f"/lone-workers/{shift}/restore", {"reason": "roster confirmed"}
        )
        return status, str(body)

    def live(self, site: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM lone_worker_shifts "
            f"WHERE site_id={site} AND withdrawn=0"
        )

    def test_restore_after_closure_return_and_checkin_refused(self) -> None:
        shift = self.shift("1", "1")
        self.checkin(shift, "2027-01-09T09:00")
        self.post_ok(
            f"/lone-workers/{shift}/close",
            {"returned_at": "2027-01-09T10:00", "reason": "Found safe"},
        )
        _status, body = self.withdraw_close_restore(shift, 1)
        self.assertIn("2027-01-08", body)
        self.assertTrue("lone return" in body or "lone check-in" in body, body[-600:])
        self.assertEqual(self.live(1), [(0,)])

        shift3 = self.shift("3", "3")
        self.checkin(shift3, "2027-01-09T09:00")
        _status, body = self.withdraw_close_restore(shift3, 3)
        self.assertIn("lone check-in", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live(3), [(0,)])

        shift2 = self.shift("2", "2")
        self.checkin(shift2, "2027-01-07T09:00")
        self.post_ok(
            f"/lone-workers/{shift2}/close",
            {"returned_at": "2027-01-08T10:00", "reason": "Back at base"},
        )
        self.withdraw_close_restore(shift2, 2)
        self.assertEqual(self.live(2), [(1,)])


if __name__ == "__main__":
    unittest.main()
