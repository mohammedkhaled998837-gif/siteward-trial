"""Restoring a fire watch signed off after closure is refused.

Hand calculation first (today 2027-01-11): Alpha0945P4 opened
2026-12-01. Permit HW-0945P4 hot_work 2027-01-07T08:00 to
2027-01-09T16:00. Mona0945P4's watch: work ended 2027-01-09
15:00, 30 minutes, until 15:30. Signed off 2027-01-10 10:00 by
Omar0945P4 while the site is open: completed 1. Withdrawn: live
0. The site then closes dated 2027-01-09, the work-ended day;
the withdrawn watch strands nothing. Restoring must be refused
naming Alpha0945P4 and 2027-01-09, because the sign-off
2027-01-10 is one day after closure; the watch stays withdrawn.
After reopening the site with a reason the same restore stands:
live 1, completed 1. Boundary: a watch signed off on the closure
day itself, 2027-01-09 16:00, restores after a 2027-01-09
closure: live 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchRestoreSignoffSiteLifeWatchdog0945P4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0945P4",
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
        self.post_ok("/companies", {"name": "Steel0945P4", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E0945P4,Sara0945P4,Operator,Alpha0945P4,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "HW-0945P4",
                "type": "hot_work",
                "site": "Alpha0945P4",
                "location": "Bay0945P4",
                "company_id": "Steel0945P4",
                "issued_by": "Lead0945P4",
                "starts_at": "2027-01-07T08:00",
                "ends_at": "2027-01-09T16:00",
                "workers": "E0945P4",
                "controls": "fire watch named0945P4",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-0945P4",
                "watcher": "Mona0945P4",
                "work_ended_at": "2027-01-09 15:00",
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

    def sign_off_withdraw_close(self, completed_at: str) -> None:
        self.post_ok(
            "/fire-watch/1",
            {
                "form": "complete",
                "completed_at": completed_at,
                "completed_by": "Omar0945P4",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM fire_watches "
                "WHERE withdrawn=0 AND completed_at<>''"
            ),
            [(1,)],
        )
        self.post_ok(
            "/fire-watch/1",
            {
                "form": "withdraw",
                "reason": "thought duplicate0945P4",
                "actor": "Lead0945P4",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fire_watches WHERE withdrawn=0"),
            [(0,)],
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-09", "closure_reason": "work finished0945P4"},
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-01-09",)])

    def restore(self) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/fire-watch/1",
            {
                "form": "restore",
                "reason": "watch confirmed0945P4",
                "actor": "Lead0945P4",
                "event_date": "2027-01-11",
            },
        )
        return status, body

    def test_restore_signoff_after_closure_refused_then_reopen_stands(self) -> None:
        self.sign_off_withdraw_close("2027-01-10 10:00")
        status, body = self.restore()
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0945P4", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(
            self.sql("SELECT withdrawn, completed_at FROM fire_watches"),
            [(1, "2027-01-10 10:00")],
        )

        self.post_ok("/sites/1/reopen", {"reason": "closure date wrong0945P4"})
        status, body = self.restore()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM fire_watches "
                "WHERE withdrawn=0 AND completed_at<>''"
            ),
            [(1,)],
        )

    def test_restore_signoff_on_closure_day_stands(self) -> None:
        self.sign_off_withdraw_close("2027-01-09 16:00")
        status, body = self.restore()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT withdrawn, completed_at FROM fire_watches"),
            [(0, "2027-01-09 16:00")],
        )


if __name__ == "__main__":
    unittest.main()
