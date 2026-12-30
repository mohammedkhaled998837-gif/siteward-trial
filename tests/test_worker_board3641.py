"""Worker board: roster per site at an entered date.

Hand calculation first (as-of 2027-03-10):
- =North3641: W1 hire 2027-03-01 employee company OWN3641;
  W2 <Lead3641> hire 2027-03-10 subcontractor no company;
  W3 hire 2027-03-11 employee (after as-of, in no dated count).
  Dated 2, with company 1, share 50.00%, employee 1,
  subcontractor 1, latest hire 2027-03-10, after 1.
- South3641: W4 hire blanked on edit screen (missing, named);
  W6 hire 2027-01-15 employee company OWN3641.
  Dated 1, with company 1, share 100.00%, missing hire 1.
- Empty3641: dated 0, share undefined, no dated worker named.
Board: sites 3, dated 3, with company 2, share 66.67%,
employee 2, subcontractor 1, after as-of 1, missing hire 1,
unassigned 0. Correct W3 hire to 2027-03-09 on worker screen:
dated 4, after 0, share 50.00%.
CSV: header + 3 rows, as-of every row, formula site escaped.
No as-of: roster counts only, share undefined, CSV refused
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
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "W3641-1,First3641,Fitter,=North3641,2027-03-01,employee\n"
    "W3641-2,<Lead3641>,Fixer,=North3641,2027-03-10,subcontractor\n"
    "W3641-3,Third3641,Fitter,=North3641,2027-03-11,employee\n"
    "W3641-4,Fourth3641,Fitter,South3641,2027-02-01,employee\n"
    "W3641-6,Sixth3641,Fitter,South3641,2027-01-15,employee\n"
)


class WorkerBoard3641Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 12)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3641 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina3641",
                "safety_manager_since": "2027-01-04",
            },
        )
        for name in ("=North3641", "South3641", "Empty3641"):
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
        self.post_ok("/companies", {"name": "OWN3641", "kind": "own"})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(
        self, path: str, fields: dict[str, str] | None = None, files: Any = None
    ) -> str:
        status, _h, body = self.c.post(path, fields or {}, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def edit(
        self,
        employee_id: str,
        site_id: str,
        name: str,
        hire: str,
        company_id: str | None = None,
    ) -> None:
        fields = {
            "employee_id": employee_id,
            "full_name": name,
            "site_id": site_id,
            "hire_date": hire,
            "employment_type": "employee",
        }
        if company_id is not None:
            fields["company_id"] = company_id
        self.post_ok(f"/workers/{employee_id}", fields)

    def seed(self) -> None:
        self.post_ok(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster3641.csv", ROSTER.encode())},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(5,)])
        self.edit("W3641-1", "1", "First3641", "2027-03-01", "1")
        self.edit("W3641-6", "2", "Sixth3641", "2027-01-15", "1")
        self.edit("W3641-4", "2", "Fourth3641", "")

    def test_board_hand_calc_csv_and_screen_move(self) -> None:
        self.seed()
        body = self.get_ok("/worker-board?asof=2027-03-10")
        for needle in (
            "Worker board",
            "sites: 3",
            "dated: 3",
            "with company: 2",
            "company share: 66.67%",
            "employee: 2",
            "subcontractor: 1",
            "after as-of: 1",
            "missing hire date: 1",
            "unassigned: 0",
            "=North3641",
            "50.00%",
            "South3641",
            "100.00%",
            "Empty3641",
            "undefined",
            "no dated worker",
            "2027-03-10",
            "&lt;Lead3641&gt;",
            "/worker-board.csv?asof=2027-03-10",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<Lead3641>", body)

        status, _h, raw = self.c.request("GET", "/worker-board.csv?asof=2027-03-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4, rows)
        self.assertTrue(all(r[0] == "2027-03-10" for r in rows[1:]), rows)
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=North3641", by_site)
        self.assertEqual(by_site["'=North3641"][2:5], ["2", "1", "50.00%"])
        self.assertEqual(by_site["South3641"][2:5], ["1", "1", "100.00%"])
        self.assertEqual(by_site["Empty3641"][4], "undefined")

        self.edit("W3641-3", "1", "Third3641", "2027-03-09")
        body = self.get_ok("/worker-board?asof=2027-03-10")
        self.assertIn("dated: 4", body)
        self.assertIn("after as-of: 0", body)
        self.assertIn("company share: 50.00%", body)

    def test_no_asof_and_bad_asof(self) -> None:
        self.seed()
        body = self.get_ok("/worker-board")
        self.assertIn("roster: 5", body)
        self.assertIn("company share: undefined", body)
        self.assertIn("no date is assumed", body)
        _s, _h, raw = self.c.request("GET", "/worker-board.csv")
        self.assertIn("asof is empty", raw)
        body = self.get_ok("/worker-board?asof=2027-02-29")
        self.assertIn("not a valid YYYY-MM-DD date", body)
        self.assertNotIn("company share:", body)
