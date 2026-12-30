"""Hours board: worked hours per site at an entered date.

Hand calculation first (as-of 2027-02-10):
- =North3637: W3637a 02-01..02-05 40h; W3637b same period
  37.5h; W3637a 02-08..02-10 24h. Complete entries 3, total
  101.5h, distinct workers 2, latest period end 2027-02-10.
- South3637: W3637c 02-01..02-05 40h complete; W3637c
  02-08..02-12 40h spans the as-of (in progress, not counted,
  never pro-rated); W3637d 02-15..02-19 40h after. Complete
  entries 1, total 40h, workers 1, in progress 1, after 1.
- Empty3637: no entries, total 0, share 0/141.5 = 0.00%, named.
Board: sites 3, complete entries 4, total 141.5h, workers 3,
in progress 1, after as-of 1. Shares of counted hours:
North 101.5/141.5 = 71.73%, South 40/141.5 = 28.27%.
Correct South's complete entry 40 -> 44 on the Hours screen:
total 145.5h, South share 44/145.5 = 30.24%, North 69.76%.
CSV: header + 3 rows, as-of in every row, formula site escaped.
No as-of: entry counts only, share undefined, CSV refused
naming asof. Bad as-of named, no counts.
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

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
    "W3637a,Ann3637,Fitter,=North3637,2027-01-04,2001-07-08,F,employee,yes\n"
    "W3637b,Ben3637,Fitter,=North3637,2027-01-04,2001-07-08,M,employee,yes\n"
    "W3637c,Cid3637,Fitter,South3637,2027-01-04,2001-07-08,M,employee,yes\n"
    "W3637d,Dee3637,Fitter,South3637,2027-01-04,2001-07-08,F,employee,yes\n"
)
HOURS = (
    "employee_id,site,period_start,period_end,hours_worked\n"
    "W3637a,=North3637,2027-02-01,2027-02-05,40\n"
    "W3637b,=North3637,2027-02-01,2027-02-05,37.5\n"
    "W3637a,=North3637,2027-02-08,2027-02-10,24\n"
    "W3637c,South3637,2027-02-01,2027-02-05,40\n"
    "W3637c,South3637,2027-02-08,2027-02-12,40\n"
    "W3637d,South3637,2027-02-15,2027-02-19,40\n"
)


class HoursBoard3637Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3637 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina3637",
                "safety_manager_since": "2027-01-04",
            },
        )
        for name in ("=North3637", "South3637", "Empty3637"):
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
        self.post_ok(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster3637.csv", ROSTER.encode())},
        )
        self.post_ok(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("hours3637.csv", HOURS.encode())},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(6,)])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(
        self,
        path: str,
        fields: dict[str, str] | None = None,
        files: dict[str, tuple[str, bytes]] | None = None,
    ) -> str:
        status, _h, body = self.c.post(path, fields or {}, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_hand_calc_csv_and_screen_move(self) -> None:
        body = self.get_ok("/hours-board?asof=2027-02-10")
        for needle in (
            "Hours board",
            "sites: 3",
            "complete entries: 4",
            "total hours: 141.5",
            "workers: 3",
            "in progress: 1",
            "after as-of: 1",
            "=North3637",
            "101.5",
            "71.73%",
            "South3637",
            "28.27%",
            "Empty3637",
            "0.00%",
            "no complete hours",
            "2027-02-10",
            "/hours-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)

        status, _h, raw = self.c.request("GET", "/hours-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4, rows)
        self.assertTrue(all(r[0] == "2027-02-10" for r in rows[1:]), rows)
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=North3637", by_site)
        self.assertEqual(
            by_site["'=North3637"][2:6], ["3", "101.5", "2", "71.73%"], rows
        )
        self.assertEqual(by_site["South3637"][2:6], ["1", "40", "1", "28.27%"])
        self.assertEqual(by_site["Empty3637"][5], "0.00%")

        # Correcting hours on the Hours screen moves the board.
        south_id = self.sql(
            "SELECT id FROM hours_entries WHERE employee_id='W3637c' "
            "AND period_end='2027-02-05'"
        )[0][0]
        self.post_ok(f"/hours/{south_id}/edit", {"hours": "44"})
        body = self.get_ok("/hours-board?asof=2027-02-10")
        self.assertIn("total hours: 145.5", body)
        self.assertIn("30.24%", body)
        self.assertIn("69.76%", body)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/hours-board")
        self.assertIn("entries: 6", body)
        self.assertIn("share: undefined", body)
        self.assertIn("no date is assumed", body)
        _s, _h, raw = self.c.request("GET", "/hours-board.csv")
        self.assertIn("asof is empty", raw)
        body = self.get_ok("/hours-board?asof=2027-02-29")
        self.assertIn("not a valid YYYY-MM-DD date", body)
        self.assertNotIn("total hours:", body)
