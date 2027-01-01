"""Closing a site before a standing fire-watch sign-off is refused.

Hand calculation first (today 2027-01-11): Alpha1050S12 opened
2026-12-01. Permit HW-1050S12 hot_work 2027-01-07T08:00 to
2027-01-07T16:00 (one day, so the permit-end closure refusal
of 7d370c7c does not mask the sign-off). Mona1050S12's watch:
work ended 2027-01-07 15:00, 30 entered minutes, until
2027-01-07 15:30, signed off
2027-01-09 10:00 while the site is open: standing completed
watches 1. Closing Alpha1050S12 on 2027-01-08 would strand the
2027-01-09 sign-off after closure, so it is refused naming
"fire watch sign-off 2027-01-09"; the site stays open and the
sign-off stands. Beta1050S12 has the same dates but its watch
is withdrawn after sign-off, so closing it on 2027-01-08
stands. Closing Alpha1050S12 on the sign-off day 2027-01-09
stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteCloseFireWatchSignoffWatchdog1050S12Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        for name in ("Alpha1050S12", "Beta1050S12"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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
        self.post_ok("/companies", {"name": "Steel1050S12", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E1050S12,Sara1050S12,Operator,Alpha1050S12,2025-01-01,employee\n"
            b"F1050S12,Omar1050S12,Operator,Beta1050S12,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id, site, worker, watcher in (
            ("HW-1050S12", "Alpha1050S12", "E1050S12", "Mona1050S12"),
            ("HW-1050S12B", "Beta1050S12", "F1050S12", "Karim1050S12"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "hot_work",
                    "site": site,
                    "location": "Bay1050S12",
                    "company_id": "Steel1050S12",
                    "issued_by": "Lead1050S12",
                    "starts_at": "2027-01-07T08:00",
                    "ends_at": "2027-01-07T16:00",
                    "workers": worker,
                    "controls": "fire watch named1050S12",
                    "work_ended_at": "",
                },
            )
            self.post_ok(
                "/fire-watch",
                {
                    "permit_id": permit_id,
                    "watcher": watcher,
                    "work_ended_at": "2027-01-07 15:00",
                    "watch_minutes": "30",
                },
            )
        for watch_pk in (1, 2):
            self.post_ok(
                f"/fire-watch/{watch_pk}",
                {
                    "form": "complete",
                    "completed_at": "2027-01-09 10:00",
                    "completed_by": "Mona1050S12",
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

    def test_close_before_standing_signoff_refused(self) -> None:
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM fire_watches "
                "WHERE withdrawn=0 AND completed_at<>''"
            ),
            [(2,)],
        )

        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S12"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("fire watch sign-off 2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        self.assertEqual(
            self.sql("SELECT completed_at FROM fire_watches WHERE id=1"),
            [("2027-01-09 10:00",)],
        )

        # A withdrawn watch's sign-off does not block closure.
        self.post_ok(
            "/fire-watch/2",
            {
                "form": "withdraw",
                "reason": "entered twice1050S12",
                "actor": "Lead1050S12",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S12"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=2"),
            [("2027-01-08",)],
        )

        # Closing on the sign-off day itself stands.
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-09", "closure_reason": "work finished1050S12"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-09",)],
        )
        self.assertEqual(
            self.sql("SELECT completed_at FROM fire_watches WHERE id=1"),
            [("2027-01-09 10:00",)],
        )


if __name__ == "__main__":
    unittest.main()
