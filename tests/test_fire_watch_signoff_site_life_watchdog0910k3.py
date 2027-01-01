"""Fire-watch sign-off dated after the site closed is refused.

Hand calculation first (today 2027-01-11): Alpha0910K3 opened
2026-12-01. Permit HW-0910K3 hot_work 2027-01-07T08:00 to
2027-01-10T16:00. Mona0910K3's watch: work ended 2027-01-07
15:00, 30 minutes, until 15:30, unsigned. The site closes
2027-01-08. Signing off at 2027-01-09 10:00, one day after
closure, must be refused naming Alpha0910K3 and 2027-01-08, and
the watch stays unsigned. Signing off on the closure day itself,
2027-01-08 16:00, stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchSignoffSiteLifeWatchdog0910K3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0910K3",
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
        self.post_ok("/companies", {"name": "Steel0910K3", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E0910K3,Sara0910K3,Operator,Alpha0910K3,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "HW-0910K3",
                "type": "hot_work",
                "site": "Alpha0910K3",
                "location": "Bay0910K3",
                "company_id": "Steel0910K3",
                "issued_by": "Lead0910K3",
                "starts_at": "2027-01-07T08:00",
                "ends_at": "2027-01-10T16:00",
                "workers": "E0910K3",
                "controls": "fire watch named0910K3",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-0910K3",
                "watcher": "Mona0910K3",
                "work_ended_at": "2027-01-07 15:00",
                "watch_minutes": "30",
            },
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0910K3"},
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

    def test_signoff_after_site_closed_refused_closure_day_stands(self) -> None:
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-01-08",)])
        status, _h, body = self.c.post(
            "/fire-watch/1",
            {
                "form": "complete",
                "completed_at": "2027-01-09 10:00",
                "completed_by": "Mona0910K3",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0910K3", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT completed_at, completed_by FROM fire_watches"),
            [("", "")],
        )

        status, _h, body = self.c.post(
            "/fire-watch/1",
            {
                "form": "complete",
                "completed_at": "2027-01-08 16:00",
                "completed_by": "Mona0910K3",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT completed_at, completed_by FROM fire_watches"),
            [("2027-01-08 16:00", "Mona0910K3")],
        )


if __name__ == "__main__":
    unittest.main()
