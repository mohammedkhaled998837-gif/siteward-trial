"""Fire watch dated outside its permit site's life is refused.

Hand calculation first (today 2027-01-11): Alpha123000 opened
2026-12-01, Beta123000 opened 2027-01-05. Hot-work HW-123000
on Alpha123000 starts 2027-01-07; its fire watch, work ended
2027-01-07 15:00 for 30 minutes, stands (live watches 1).
Close Alpha123000 2027-01-08. A fire watch for HW-123001 work
ended 2027-01-09 15:00 is refused naming Alpha123000 and
2027-01-08, live stays 1; correcting HW-123000's watch to
2027-01-09 15:00 is refused the same and work_ended_at stays
2027-01-07 15:00. On Beta123000 a watch work ended
2027-01-04 15:00, before opening, is refused naming
Beta123000 and 2027-01-05; HW-123002's watch work ended
2027-01-09 15:00 stands (live 2, permit starts 2027-01-07).
Closing Beta123000 at 2027-01-08 would strand that watch, so
closure is refused naming the fire watch and 2027-01-09 and
Beta123000 stays open. Withdraw the watch, close Beta123000
2027-01-08 stands, restoring it is refused naming Beta123000
and 2027-01-08, live stays 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchSiteLifeWd123000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        for name, opened in (
            ("Alpha123000", "2026-12-01"),
            ("Beta123000", "2027-01-05"),
        ):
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
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.post_ok("/companies", {"name": "Steel123000", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E123000,Sara123000,Operator,Alpha123000,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id, site in (
            ("HW-123000", "Alpha123000"),
            ("HW-123001", "Alpha123000"),
            ("HW-123002", "Beta123000"),
            ("HW-123003", "Beta123000"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "hot_work",
                    "site": site,
                    "location": f"Bay{permit_id}",
                    "company_id": "Steel123000",
                    "issued_by": "Lead123000",
                    "starts_at": "2027-01-07T08:00",
                    "ends_at": "2027-01-08T16:00",
                    "workers": "E123000",
                    "controls": "fire watch named123000",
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

    def live(self) -> list[tuple[Any, ...]]:
        return self.sql("SELECT COUNT(*) FROM fire_watches WHERE withdrawn=0")

    def watch(self, permit_id: str, ended: str) -> dict[str, str]:
        return {
            "permit_id": permit_id,
            "watcher": "Mona123000",
            "work_ended_at": ended,
            "watch_minutes": "30",
        }

    def test_fire_watch_outside_site_life_refused(self) -> None:
        self.post_ok("/fire-watch", self.watch("HW-123000", "2027-01-07 15:00"))
        self.assertEqual(self.live(), [(1,)])
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished123000"},
        )
        self.refused(
            "/fire-watch",
            self.watch("HW-123001", "2027-01-09 15:00"),
            "Alpha123000",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(1,)])
        self.refused(
            "/fire-watch/1",
            {
                "form": "correct",
                "watcher": "Mona123000",
                "work_ended_at": "2027-01-09 15:00",
                "watch_minutes": "30",
                "reason": "wrong day123000",
                "actor": "Lead123000",
                "event_date": "2027-01-11",
            },
            "Alpha123000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT work_ended_at FROM fire_watches WHERE id=1"),
            [("2027-01-07 15:00",)],
        )
        self.refused(
            "/fire-watch",
            self.watch("HW-123003", "2027-01-04 15:00"),
            "Beta123000",
            "2027-01-05",
        )
        self.assertEqual(self.live(), [(1,)])
        self.post_ok("/fire-watch", self.watch("HW-123002", "2027-01-09 15:00"))
        self.assertEqual(self.live(), [(2,)])
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished123000"},
            "fire watch",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])
        self.post_ok(
            "/fire-watch/2",
            {
                "form": "withdraw",
                "reason": "entered twice123000",
                "actor": "Lead123000",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished123000"},
        )
        self.refused(
            "/fire-watch/2",
            {
                "form": "restore",
                "reason": "needed123000",
                "actor": "Lead123000",
                "event_date": "2027-01-11",
            },
            "Beta123000",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(1,)])


if __name__ == "__main__":
    unittest.main()
