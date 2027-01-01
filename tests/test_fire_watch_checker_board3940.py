"""Fire-watch checker board: timed checks per checker.

Hand calculation first (README, Hot-work fire watch: 29 CFR
1926.352 requires a fire watch for a sufficient period after
hot work and sets no check quota or clear-rate target, so none
is assumed), as of 2027-02-10 12:00:
- =Mona3940 <b>lead</b>: HW-A3940 clear 2027-02-01 10:00,
  HW-B3940 smoke_or_fire 2027-02-09 12:00, HW-A3940 clear
  2027-02-05 10:00 withdrawn, HW-A3940 clear 2027-02-15
  10:00 after. Live 2, clear 1, smoke_or_fire 1, share
  50.00%, watches 2, sites 2, latest HW-B3940 smoke_or_fire
  1440 minutes before.
- Omar3940: HW-C3940 clear 2027-02-03 10:00 (watch later
  withdrawn), HW-A3940 clear 2027-02-10 11:00. Live 1, clear
  1, share 100.00%, watches 1, sites 1, latest HW-A3940 clear
  60 minutes before.
- Sara3940: HW-B3940 clear 2027-02-20 10:00 only, after.
  Live 0, share undefined, no live check by then.
Totals: checkers 3, live checks 3, clear 2, smoke_or_fire 1,
clear share 66.67%, withdrawn 1, on withdrawn watches 1,
after as-of 2. CSV header + 3 rows, as_of in every row,
formula checker escaped. Recording Sara3940 clear on
HW-A3940 2027-02-10 11:30 moves the board: live 4, clear 3,
share 75.00%.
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
MONA = "=Mona3940 <b>lead</b>"


class FireWatchCheckerBoard3940Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3940", "Site B3940"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Checker Co3940",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
            "employment_type,day_to_day_supervised\n"
            "W3940,Worker3940,Hand,Site A3940,2026-01-05,2001-07-08,F,"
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
                "name": "Checker Co3940",
                "kind": "own",
                "contact": "Lead3940",
                "scope": "hot work",
            },
        )
        self.watch("HW-A3940", "Site A3940", "2027-01-15")
        self.watch("HW-B3940", "Site B3940", "2027-01-15")
        self.watch("HW-C3940", "Site A3940", "2027-01-15")
        self.record("HW-A3940", "2027-02-01 10:00", MONA, "clear")
        self.record("HW-B3940", "2027-02-09 12:00", MONA, "smoke_or_fire")
        gone = self.record("HW-A3940", "2027-02-05 10:00", MONA, "clear")
        self.post_ok(
            f"/fire-watch/{self.pk('HW-A3940')}",
            {
                "form": "withdraw_check",
                "check_id": str(gone),
                "reason": "wrong watch3940",
                "actor": "Lead3940",
                "event_date": "2027-02-05",
            },
        )
        self.record("HW-A3940", "2027-02-15 10:00", MONA, "clear")
        self.record("HW-C3940", "2027-02-03 10:00", "Omar3940", "clear")
        self.record("HW-A3940", "2027-02-10 11:00", "Omar3940", "clear")
        self.record("HW-B3940", "2027-02-20 10:00", "Sara3940", "clear")
        self.post_ok(
            f"/fire-watch/{self.pk('HW-C3940')}",
            {
                "form": "withdraw",
                "reason": "watch retired3940",
                "actor": "Lead3940",
                "event_date": "2027-02-09",
            },
        )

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

    def watch(self, permit_id: str, site: str, day: str) -> None:
        self.post_ok(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "hot_work",
                "site": site,
                "location": f"Bay {permit_id}",
                "company_id": "Checker Co3940",
                "issued_by": "Lead3940",
                "starts_at": f"{day}T08:00",
                "ends_at": f"{day}T09:00",
                "workers": "W3940",
                "controls": "attendant named3940",
                "work_ended_at": f"{day}T09:00",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": permit_id,
                "watcher": f"Watcher3940 {permit_id}",
                "work_ended_at": f"{day} 09:00",
                "watch_minutes": "45",
            },
        )

    def record(self, permit_id: str, at: str, checker: str, result: str) -> int:
        self.post_ok(
            f"/fire-watch/{self.pk(permit_id)}",
            {
                "form": "record_check",
                "checked_at": at,
                "checked_by": checker,
                "result": result,
                "note": "smoke seen3940" if result == "smoke_or_fire" else "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM fire_watch_checks")[0][0])

    def board(self, query: str = f"?as_of={AS_OF}") -> str:
        status, _h, body = self.c.request("GET", f"/fire-watch-checker-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Fire-watch checker board",
            "checkers: 3",
            "live checks: 3",
            "clear: 2",
            "smoke_or_fire: 1",
            "withdrawn: 1",
            "on withdrawn watches: 1",
            "after as-of: 2",
            "clear share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "HW-B3940",
            "1440 minutes",
            "60 minutes",
            "no live check by then",
            "/fire-watch-checker-board.csv?as_of=2027-02-10T12:00",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/fire-watch-checker-board.csv?as_of={AS_OF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == AS_OF for r in rows[1:]))
        self.assertIn("'=Mona3940", text)
        self.record("HW-A3940", "2027-02-10 11:30", "Sara3940", "clear")
        moved = self.board()
        self.assertIn("live checks: 4", moved)
        self.assertIn("clear: 3", moved)
        self.assertIn("clear share: 75.00%", moved)

    def test_no_as_of_and_bad_as_of(self) -> None:
        body = self.board("")
        self.assertIn("no moment is assumed", body)
        self.assertIn("clear share: undefined", body)
        bad = self.board("?as_of=2027-13-40T99:99")
        self.assertIn("2027-13-40T99:99", bad)
        self.assertNotIn("live checks:", bad)
        _status, _h, text = self.c.request("GET", "/fire-watch-checker-board.csv")
        self.assertIn("as_of is empty", text)


if __name__ == "__main__":
    unittest.main()
