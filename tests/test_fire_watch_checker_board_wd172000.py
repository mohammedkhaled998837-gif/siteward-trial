"""Fire-watch checker board counts a respelled checker once.

Hand calculation first, as of 2027-02-10T12:00:
- "Mona 172000": HW-A172000 clear 2027-02-01 10:00, site A.
- Same person respelled "mona  172000": HW-B172000
  smoke_or_fire 2027-02-09 12:00, site B.
- Omar172000: HW-A172000 clear 2027-02-08 10:00, site A.
Expected: checkers 2 not 3, live 3, clear 2, smoke_or_fire 1,
clear share 66.67%; Mona live 2, clear 1, smoke_or_fire 1,
50.00%, watches 2, sites 2, latest HW-B172000 smoke_or_fire
1440 minutes before. CSV header + 2 rows, live sum 3,
"Mona 172000" once. Recording "MONA 172000" clear on
HW-B172000 2027-02-10 11:00: live 4, clear 3, share 75.00%,
checkers still 2, Mona live 3 clear 2 share 66.67%.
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
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

AS_OF = "2027-02-10T12:00"


class FireWatchCheckerBoardWd172000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A172000", "Site B172000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Checker Co172000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
            "employment_type,day_to_day_supervised\n"
            "W172000,Worker172000,Hand,Site A172000,2026-01-05,2001-07-08,F,"
            "employee,yes\n"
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
                "name": "Checker Co172000",
                "kind": "own",
                "contact": "Lead172000",
                "scope": "hot work",
            },
        )
        self.watch("HW-A172000", "Site A172000")
        self.watch("HW-B172000", "Site B172000")
        self.record("HW-A172000", "2027-02-01 10:00", "Mona 172000", "clear")
        self.record("HW-B172000", "2027-02-09 12:00", "mona  172000", "smoke_or_fire")
        self.record("HW-A172000", "2027-02-08 10:00", "Omar172000", "clear")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def pk(self, permit_id: str) -> int:
        return int(
            self.sql(
                "SELECT w.id FROM fire_watches w JOIN permits p "
                f"ON p.id=w.permit_pk WHERE p.permit_id='{permit_id}'"
            )[0][0]
        )

    def watch(self, permit_id: str, site: str) -> None:
        self.post_ok(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "hot_work",
                "site": site,
                "location": f"Bay {permit_id}",
                "company_id": "Checker Co172000",
                "issued_by": "Lead172000",
                "starts_at": "2027-01-15T08:00",
                "ends_at": "2027-01-15T09:00",
                "workers": "W172000",
                "controls": "attendant named172000",
                "work_ended_at": "2027-01-15T09:00",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": permit_id,
                "watcher": f"Watcher172000 {permit_id}",
                "work_ended_at": "2027-01-15 09:00",
                "watch_minutes": "45",
            },
        )

    def record(self, permit_id: str, at: str, checker: str, result: str) -> None:
        self.post_ok(
            f"/fire-watch/{self.pk(permit_id)}",
            {
                "form": "record_check",
                "checked_at": at,
                "checked_by": checker,
                "result": result,
                "note": "smoke seen172000" if result == "smoke_or_fire" else "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request(
            "GET", f"/fire-watch-checker-board?as_of={AS_OF}"
        )
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_checker_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "checkers: 2",
            "live checks: 3",
            "clear: 2",
            "smoke_or_fire: 1",
            "clear share: 66.67%",
            "2 live · 1 clear · 1 smoke_or_fire",
            "50.00%",
            "2 watches · 2 sites",
            "HW-B172000 smoke_or_fire",
            "1440 minutes before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 172000"), 1)
        status, _h, text = self.c.request(
            "GET", f"/fire-watch-checker-board.csv?as_of={AS_OF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 172000"), 1)
        self.record("HW-B172000", "2027-02-10 11:00", "MONA 172000", "clear")
        moved = self.board()
        for needle in (
            "checkers: 2",
            "live checks: 4",
            "clear: 3",
            "clear share: 75.00%",
            "3 live · 2 clear · 1 smoke_or_fire",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
