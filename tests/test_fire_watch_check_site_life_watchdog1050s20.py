"""Fire-watch check dated after its site closed is refused.

Hand calculation first (today 2027-01-11): Alpha1050S20 opened
2026-12-01. Permit HW-1050S20 hot_work 2027-01-07T08:00 to
2027-01-10T16:00. Watch: work ended 2027-01-07 15:00, 30
minutes, until 15:30, unsigned. A clear check 2027-01-09 10:00
recorded while the site is open stands (standing 1, total 1).
Closing the site 2027-01-08 must be refused naming the stranded
fire watch check 2027-01-09, closed_date stays ''. Withdrawing
that check (standing 0) lets the 2027-01-08 closure stand.
Restoring the 2027-01-09 check is then refused naming
Alpha1050S20 and 2027-01-08 and it stays withdrawn; recording a
new 2027-01-09 11:00 check is refused the same way (total stays
1); a check on the closure day itself, 2027-01-08 10:00, stands
(standing 1, total 2); correcting it to 2027-01-09 12:00 is
refused and checked_at stays 2027-01-08 10:00.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchCheckSiteLifeWatchdog1050S20Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S20",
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
        self.post_ok("/companies", {"name": "Steel1050S20", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E1050S20,Sara1050S20,Operator,Alpha1050S20,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "HW-1050S20",
                "type": "hot_work",
                "site": "Alpha1050S20",
                "location": "Bay1050S20",
                "company_id": "Steel1050S20",
                "issued_by": "Lead1050S20",
                "starts_at": "2027-01-07T08:00",
                "ends_at": "2027-01-07T16:00",
                "workers": "E1050S20",
                "controls": "fire watch named1050S20",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-1050S20",
                "watcher": "Mona1050S20",
                "work_ended_at": "2027-01-07 15:00",
                "watch_minutes": "30",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def post_refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def check(self, at: str) -> dict[str, str]:
        return {
            "form": "record_check",
            "checked_at": at,
            "checked_by": "Mona1050S20",
            "result": "clear",
            "note": "",
        }

    def test_check_after_site_closed_refused_closure_day_stands(self) -> None:
        self.post_ok("/fire-watch/1", self.check("2027-01-09 10:00"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fire_watch_checks WHERE withdrawn=0"),
            [(1,)],
        )
        self.post_refused(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S20"},
            "fire watch check",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])

        reason = {
            "check_id": "1",
            "reason": "duplicate sheet1050S20",
            "actor": "Layla1050S20",
            "event_date": "2027-01-11",
        }
        self.post_ok("/fire-watch/1", {"form": "withdraw_check", **reason})
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S20"},
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-01-08",)])

        self.post_refused(
            "/fire-watch/1",
            {"form": "restore_check", **reason},
            "Alpha1050S20",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT withdrawn FROM fire_watch_checks WHERE id=1"), [(1,)]
        )
        self.post_refused(
            "/fire-watch/1",
            self.check("2027-01-09 11:00"),
            "Alpha1050S20",
            "2027-01-08",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watch_checks"), [(1,)])

        self.post_ok("/fire-watch/1", self.check("2027-01-08 10:00"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fire_watch_checks WHERE withdrawn=0"),
            [(1,)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watch_checks"), [(2,)])

        self.post_refused(
            "/fire-watch/1",
            {
                "form": "correct_check",
                "check_id": "2",
                "checked_at": "2027-01-09 12:00",
                "checked_by": "Mona1050S20",
                "result": "clear",
                "note": "",
                "reason": "wrong day1050S20",
                "actor": "Layla1050S20",
                "event_date": "2027-01-11",
            },
            "Alpha1050S20",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT checked_at FROM fire_watch_checks WHERE id=2"),
            [("2027-01-08 10:00",)],
        )
