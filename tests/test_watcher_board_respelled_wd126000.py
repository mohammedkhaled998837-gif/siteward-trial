"""Watcher board counts a respelled watcher once.

Hand calculation first, as of 2027-02-10 12:00 (today
2027-02-25): HW-A126000 at "Alpha 126000" watched by
"Mona 126000", work ended 2027-02-09 09:00, 60 entered minutes,
signed off 10:05 by "Mona 126000" (completed). HW-B126000 at
"alpha  126000" (the same site respelled) watched by
"mona  126000" (the same watcher respelled), work ended
2027-02-10 08:00, 45 minutes, until 08:45, no sign-off, so
overdue 195 minutes. HW-C126000 at Beta126000 watched by
Omar126000, ended 2027-02-10 11:30, 60 minutes, until 12:30,
still watching. Expected: watchers 2 not 3, live 3, completed
1, watching 1, overdue 1, completed share 33.33%; the Mona row
live 2, completed 1, overdue 1, share 50.00%, sites 1, permits
2, sign-off names 1, latest HW-B126000 240 minutes before,
oldest overdue HW-B126000 195 minutes. CSV header + 2 rows,
live sum 3, "Mona 126000" once. Signing HW-B126000 off on the
screen at 12:00 by "MONA 126000" moves the board: completed 2,
overdue 0, share 66.67%, Mona share 100.00%, sign-off names
still 1, watchers still 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

AS_OF = "2027-02-10T12:00"


class WatcherBoardRespelledWd126000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        self.c.post("/settings", {"import_date_format": "DMY"})
        for name in ("Alpha 126000", "Beta126000"):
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
        roster = (
            "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
            "employment_type,day_to_day_supervised\n"
            "W03,Worker Three126000,Hand,Alpha 126000,2026-01-05,"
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
                "name": "OWN126000",
                "kind": "own",
                "contact": "c126000",
                "scope": "site work",
            },
        )
        for permit_id, site, ended in (
            ("HW-A126000", "Alpha 126000", "2027-02-09T09:00"),
            ("HW-B126000", "alpha  126000", "2027-02-10T08:00"),
            ("HW-C126000", "Beta126000", "2027-02-10T11:30"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "hot_work",
                    "site": site,
                    "location": f"Bay-{permit_id}",
                    "company_id": "OWN126000",
                    "issued_by": "Layla126000",
                    "starts_at": "2027-02-01T08:00",
                    "ends_at": "2027-02-28T16:00",
                    "workers": "W03",
                    "controls": "attendant named126000",
                    "work_ended_at": ended,
                },
            )
        for permit_id, watcher, ended, minutes in (
            ("HW-A126000", "Mona 126000", "2027-02-09 09:00", "60"),
            ("HW-B126000", "mona  126000", "2027-02-10 08:00", "45"),
            ("HW-C126000", "Omar126000", "2027-02-10 11:30", "60"),
        ):
            self.post_ok(
                "/fire-watch",
                {
                    "permit_id": permit_id,
                    "watcher": watcher,
                    "work_ended_at": ended,
                    "watch_minutes": minutes,
                },
            )
        self.a_id = self.watch_id("HW-A126000")
        self.b_id = self.watch_id("HW-B126000")
        self.post_ok(
            f"/fire-watch/{self.a_id}",
            {
                "form": "complete",
                "completed_at": "2027-02-09 10:05",
                "completed_by": "Mona 126000",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def watch_id(self, permit_id: str) -> int:
        return int(
            self.sql(
                "SELECT fw.id FROM fire_watches fw JOIN permits p "
                "ON p.id=fw.permit_pk WHERE p.permit_id=?",
                (permit_id,),
            )[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/watcher-board?as_of={AS_OF}")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        return str(body)

    def test_respelled_watcher_is_one_row(self) -> None:
        body = self.board()
        for needle in (
            "watchers: 2",
            "live watches: 3",
            "completed: 1",
            "watching: 1",
            "overdue: 1",
            "completed share: 33.33%",
            "2 live watches · 1 completed · 0 watching · 1 overdue",
            "1 sites · 2 permits · 1 sign-off names",
            "50.00%",
            "HW-B126000 work ended 2027-02-10 08:00, 240 minutes before",
            "oldest overdue HW-B126000 195 minutes overdue",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 126000"), 1)
        status, _h, text = self.c.request("GET", f"/watcher-board.csv?as_of={AS_OF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 126000"), 1)
        mona = [r for r in rows[1:] if r[1] == "Mona 126000"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0][2:6], ["2", "1", "0", "1"])
        self.assertEqual(mona[0][8:12], ["50.00%", "1", "2", "1"])

        self.post_ok(
            f"/fire-watch/{self.b_id}",
            {
                "form": "complete",
                "completed_at": "2027-02-10 12:00",
                "completed_by": "MONA 126000",
            },
        )
        moved = self.board()
        for needle in (
            "watchers: 2",
            "completed: 2",
            "overdue: 0",
            "completed share: 66.67%",
            "100.00%",
            "1 sites · 2 permits · 1 sign-off names",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
