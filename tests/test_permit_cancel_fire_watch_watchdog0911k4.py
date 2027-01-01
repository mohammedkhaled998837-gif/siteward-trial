"""Cancelling a hot-work permit must not bypass its live fire watch.

Hand calculation first (today 2027-01-11):
- Site Alpha0911K4 opened 2026-12-01.
- HW-0911K4 hot_work 08:00-16:00; fire watch work ended 10:00,
  45 minutes, so watch until 10:45, watcher Mona0911K4, unsigned.
- Cancel at 11:00: refused naming permit, watcher and 10:45;
  permit stays open, live incomplete watches stay 1.
- Sign off at 10:50 (after 10:45): stands; cancel at 11:00 then
  stands, state cancelled.
- Control HW2-0911K4 with no fire watch: cancel stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitCancelFireWatch0911K4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {"hot_work_fire_watch_minutes": "30", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0911K4",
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
        roster = (
            "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
            "employment_type,day_to_day_supervised\n"
            "W03,Worker Three0911K4,Hand,Alpha0911K4,2026-01-05,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.post_ok(
            "/companies",
            {
                "name": "OWN0911K4",
                "kind": "own",
                "contact": "c0911k4",
                "scope": "site work",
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

    def issue(self, permit_id: str) -> int:
        body = self.post_ok(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "hot_work",
                "site": "Alpha0911K4",
                "location": "Yard0911K4",
                "company_id": "OWN0911K4",
                "issued_by": "Layla0911K4",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "W03",
                "controls": "attendant named0911k4",
                "work_ended_at": "2027-01-11T10:00",
            },
        )
        rows = self.sql("SELECT id FROM permits WHERE permit_id=?", (permit_id,))
        self.assertTrue(rows, body[-1500:])
        return int(rows[0][0])

    def test_cancel_refused_while_fire_watch_unsigned(self) -> None:
        hw = self.issue("HW-0911K4")
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-0911K4",
                "watcher": "Mona0911K4",
                "work_ended_at": "2027-01-11 10:00",
                "watch_minutes": "45",
            },
        )
        _s, _h, body = self.c.post(
            f"/permits/{hw}/cancel",
            {"reason": "rain0911k4", "cancelled_at": "2027-01-11T11:00"},
        )
        for needle in ("HW-0911K4", "Mona0911K4", "2027-01-11 10:45"):
            self.assertIn(needle, body, body[-600:])
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (hw,)), [("open",)]
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM fire_watches "
                "WHERE withdrawn=0 AND completed_at=''"
            ),
            [(1,)],
        )
        fw = self.sql("SELECT id FROM fire_watches WHERE permit_pk=?", (hw,))[0][0]
        self.post_ok(
            f"/fire-watch/{fw}",
            {
                "form": "complete",
                "completed_at": "2027-01-11 10:50",
                "completed_by": "Mona0911K4",
            },
        )
        self.post_ok(
            f"/permits/{hw}/cancel",
            {"reason": "rain0911k4", "cancelled_at": "2027-01-11T11:00"},
        )
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (hw,)),
            [("cancelled",)],
        )
        hw2 = self.issue("HW2-0911K4")
        self.post_ok(
            f"/permits/{hw2}/cancel",
            {"reason": "rain0911k4", "cancelled_at": "2027-01-11T11:00"},
        )
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (hw2,)),
            [("cancelled",)],
        )


if __name__ == "__main__":
    unittest.main()
