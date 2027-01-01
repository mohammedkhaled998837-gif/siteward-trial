"""Fire-watch board over the existing register (1926.352).

Hand calculation first, board read at 2027-05-01 12:00:
- Alpha3544: HW-A1 ended 10:00 +45m until 10:45, still watching,
  overdue 75 minutes, watcher Mona3544, checks clear 1 alarm 1.
  HW-A2 ended 11:00 +30m, completed 11:35, check clear 1.
  HW-A3 ended 11:30 +60m until 12:30, watching, not overdue.
  Site: watches 3, watching 2, overdue 1, completed 1,
  completed share 33.33%, checks clear 2, alarm 1.
- =Beta3544: HW-B1 ended 09:00 +30m, completed 09:40, clear 1.
  Site: watches 1, completed 1, share 100.00%.
- Gamma3544: no watch, share undefined.
- One withdrawn watch and one ending 13:00 (after as-of) are
  counted apart and enter no site count.
Totals: sites 3, with watch 2, without 1, watches 4, watching 2,
overdue 1, completed 2, share 50.00%, clear 3, alarm 1.
Signing HW-A1 off at 12:05 and reading at 12:10: overdue 0,
completed 3, share 75.00%; Alpha completed 2, share 66.67%.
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


class FireWatchBoard3454Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 1)))
        self.c.post("/settings", {"import_date_format": "DMY"})
        for name in ("Alpha3544", "=Beta3544", "Gamma3544"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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
            "W3544,Worker3544,Hand,Alpha3544,2026-01-05,2001-07-08,F,"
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
                "name": "OWN3544",
                "kind": "own",
                "contact": "c3544",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def watch(
        self, permit: str, site: str, watcher: str, ended: str, minutes: str
    ) -> int:
        self.post_ok(
            "/permits",
            {
                "permit_id": permit,
                "type": "hot_work",
                "site": site,
                "location": f"Yard3544 {permit}",
                "company_id": "OWN3544",
                "issued_by": "Layla3544",
                "starts_at": "2027-05-01T08:00",
                "ends_at": "2027-05-01T16:00",
                "workers": "W3544",
                "controls": "attendant named3544",
                "work_ended_at": ended.replace(" ", "T"),
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": permit,
                "watcher": watcher,
                "work_ended_at": ended,
                "watch_minutes": minutes,
            },
        )
        return int(
            self.sql(
                "SELECT fw.id FROM fire_watches fw JOIN permits p "
                "ON p.id=fw.permit_pk WHERE p.permit_id=?",
                (permit,),
            )[0][0]
        )

    def check(self, pk: int, at: str, result: str, note: str = "") -> None:
        self.post_ok(
            f"/fire-watch/{pk}",
            {
                "form": "record_check",
                "checked_at": at,
                "checked_by": "Mona3544",
                "result": result,
                "note": note,
            },
        )

    def complete(self, pk: int, at: str) -> None:
        self.post_ok(
            f"/fire-watch/{pk}",
            {"form": "complete", "completed_at": at, "completed_by": "Mona3544"},
        )

    def seed(self) -> int:
        a1 = self.watch("HW-A1", "Alpha3544", "Mona3544", "2027-05-01 10:00", "45")
        self.check(a1, "2027-05-01 10:20", "smoke_or_fire", "smoke seen3544")
        self.check(a1, "2027-05-01 10:40", "clear")
        a2 = self.watch("HW-A2", "Alpha3544", "Omar3544", "2027-05-01 11:00", "30")
        self.check(a2, "2027-05-01 11:20", "clear")
        self.complete(a2, "2027-05-01 11:35")
        self.watch("HW-A3", "Alpha3544", "Omar3544", "2027-05-01 11:30", "60")
        b1 = self.watch("HW-B1", "=Beta3544", "Sara3544", "2027-05-01 09:00", "30")
        self.check(b1, "2027-05-01 09:20", "clear")
        self.complete(b1, "2027-05-01 09:40")
        withdrawn = self.watch(
            "HW-W1", "Gamma3544", "Sara3544W", "2027-05-01 09:00", "30"
        )
        self.post_ok(
            f"/fire-watch/{withdrawn}",
            {
                "form": "withdraw",
                "reason": "logged twice3544",
                "actor": "Sara3544",
                "event_date": "2027-05-01",
            },
        )
        self.watch("HW-L1", "Gamma3544", "Sara3544", "2027-05-01 13:00", "30")
        return a1

    def test_board_counts_csv_and_signoff_moves_it(self) -> None:
        a1 = self.seed()
        body = self.get_ok("/fire-watch-board?as_of=2027-05-01T12:00")
        for needle in (
            "sites: 3",
            "with a watch: 2",
            "without a watch: 1",
            "watches: 4",
            "watching: 2",
            "overdue: 1",
            "completed: 2",
            "completed share: 50.00%",
            "clear checks: 3",
            "alarm checks: 1",
            "withdrawn watches: 1",
            "watches after as-of: 1",
            "Alpha3544",
            "watches: 3",
            "completed share: 33.33%",
            "oldest overdue HW-A1 by Mona3544, 75 minutes overdue",
            "completed share: 100.00%",
            "Gamma3544",
            "no watch recorded by this moment",
            "completed share: undefined",
            "/fire-watch-board.csv?as_of=2027-05-01T12:00",
        ):
            self.assertIn(needle, body)
        status, _h, payload = self.c.request(
            "GET", "/fire-watch-board.csv?as_of=2027-05-01T12:00"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(payload)))
        self.assertEqual(len(rows), 3)
        by_site = {r["site"]: r for r in rows}
        self.assertEqual(by_site["Alpha3544"]["as_of"], "2027-05-01 12:00")
        self.assertEqual(by_site["Alpha3544"]["watches"], "3")
        self.assertEqual(by_site["Alpha3544"]["overdue"], "1")
        self.assertEqual(by_site["Alpha3544"]["completed_share"], "33.33%")
        self.assertEqual(by_site["Alpha3544"]["oldest_overdue_permit"], "HW-A1")
        self.assertEqual(by_site["Alpha3544"]["oldest_overdue_minutes"], "75")
        self.assertEqual(by_site["'=Beta3544"]["completed_share"], "100.00%")
        self.assertEqual(by_site["Gamma3544"]["completed_share"], "undefined")
        # No as-of: no overdue counts from a hidden clock; CSV refused.
        body = self.get_ok("/fire-watch-board")
        self.assertIn("enter the as-of moment", body)
        self.assertNotIn("overdue: 1", body)
        _s, _h, payload = self.c.request("GET", "/fire-watch-board.csv")
        self.assertIn("as_of is empty", payload)
        _s, _h, payload = self.c.request("GET", "/fire-watch-board?as_of=nope")
        self.assertIn("is not a valid YYYY-MM-DDTHH:MM", payload)
        # Sign-off on the register screen moves the board.
        self.complete(a1, "2027-05-01 12:05")
        body = self.get_ok("/fire-watch-board?as_of=2027-05-01T12:10")
        self.assertIn("overdue: 0", body)
        self.assertIn("completed: 3", body)
        self.assertIn("completed share: 75.00%", body)
        self.assertIn("completed share: 66.67%", body)


if __name__ == "__main__":
    unittest.main()
