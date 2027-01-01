"""Fire watch work ended before its permit starts is refused.

Hand calculation first (today 2027-01-11): Alpha0904J3 opened
2026-12-01. Permit HW-0904J3 hot_work starts 2027-01-07T08:00,
ends 2027-01-10T16:00. A watch work ended 2027-01-06 15:00 for
30 minutes ends 2027-01-06 15:30, 17 hours before the permit
starts, so logging it is refused naming HW-0904J3, the work end
and the start, and live watches stay 0. Work ended 2027-01-07
15:00 stands (live 1, until 15:30). Correcting the work end to
2027-01-07 07:59, one minute before the start, is refused the
same and work_ended_at stays 2027-01-07 15:00 with no correction
note. Correcting it to 2027-01-07 08:00, the start minute
itself, stands (until 08:30, live 1).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchBeforePermitWatchdog0904J3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0904J3",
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
        self.post_ok("/companies", {"name": "Steel0904J3", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E0904J3,Sara0904J3,Operator,Alpha0904J3,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "HW-0904J3",
                "type": "hot_work",
                "site": "Alpha0904J3",
                "location": "Bay0904J3",
                "company_id": "Steel0904J3",
                "issued_by": "Lead0904J3",
                "starts_at": "2027-01-07T08:00",
                "ends_at": "2027-01-10T16:00",
                "workers": "E0904J3",
                "controls": "fire watch named0904J3",
                "work_ended_at": "",
            },
        )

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

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def watch(self, ended: str) -> dict[str, str]:
        return {
            "permit_id": "HW-0904J3",
            "watcher": "Mona0904J3",
            "work_ended_at": ended,
            "watch_minutes": "30",
        }

    def correct(self, ended: str) -> dict[str, str]:
        return {
            "form": "correct",
            "watcher": "Mona0904J3",
            "work_ended_at": ended,
            "watch_minutes": "30",
            "reason": "typed the wrong day0904J3",
            "actor": "Lead0904J3",
            "event_date": "2027-01-11",
        }

    def test_work_ended_before_permit_start_refused(self) -> None:
        self.refused(
            "/fire-watch",
            self.watch("2027-01-06 15:00"),
            "HW-0904J3",
            "2027-01-06 15:00",
            "2027-01-07 08:00",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fire_watches WHERE withdrawn=0"), [(0,)]
        )
        self.post_ok("/fire-watch", self.watch("2027-01-07 15:00"))
        self.assertEqual(
            self.sql(
                "SELECT work_ended_at, watch_minutes FROM fire_watches "
                "WHERE withdrawn=0"
            ),
            [("2027-01-07 15:00", 30)],
        )
        self.refused(
            "/fire-watch/1",
            self.correct("2027-01-07 07:59"),
            "HW-0904J3",
            "2027-01-07 07:59",
            "2027-01-07 08:00",
        )
        self.assertEqual(
            self.sql("SELECT work_ended_at, correction_note FROM fire_watches"),
            [("2027-01-07 15:00", "")],
        )
        self.post_ok("/fire-watch/1", self.correct("2027-01-07 08:00"))
        self.assertEqual(
            self.sql("SELECT work_ended_at FROM fire_watches WHERE withdrawn=0"),
            [("2027-01-07 08:00",)],
        )
