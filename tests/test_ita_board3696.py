"""ITA board: ITA file readiness per site at an entered year.

Hand calculation first (29 CFR 1904.41 electronic submission;
the board reuses the year-end screen's own establishment and
case checks, so a site is ready exactly when its ITA files
could be made), year 2026:
- =North3696 complete identity, 2026 summary entered and
  certified, one recordable case with every ITA case field:
  ready, establishment problems 0, case problems 0.
- South3696 EIN and size code blank, no 2026 summary:
  establishment problems 3 (EIN, size category, summary not
  entered); one recordable case missing job title and hire
  date: case problems 2; not ready.
- East3696 complete identity, 2026 summary entered, not
  certified, no case: ready (certification is the 300A step,
  not an ITA file field), summary present, not certified.
Totals: sites 3, ready 2, not ready 1, ready share 66.67%,
summaries present 2, certified 1, recordable cases 2,
establishment problems 3, case problems 2. No employee name
anywhere on the board or CSV.
Filling South3696's EIN and size on its site screen and
entering its 2026 summary on the 300A screen moves the board:
establishment problems 0, ready still 2 (its case problems
remain).
CSV: header + 3 rows, year in every row, formula site escaped.
No year: recorded counts only, ready share undefined, CSV
refused naming year. Bad year named, no counts.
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
from tests.test_site_board3664 import BASE

CASE = {
    "job_title": "Carpenter",
    "location": "Deck",
    "description": "Cut hand",
    "body_part": "Hand",
    "object_substance": "Saw",
    "date_of_birth": "1990-01-01",
    "hire_date": "2020-01-01",
    "nar_before": "Cutting board",
    "nar_what_happened": "Blade slipped",
    "nar_injury": "Laceration",
}


class ItaBoard3696Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3696 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina3696",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.post_ok("/sites", dict(BASE, name="=North3696", opened_date="2026-01-05"))
        self.post_ok(
            "/sites",
            dict(
                BASE,
                name="South3696",
                opened_date="2026-06-01",
                ein_number="",
                size_code="",
            ),
        )
        self.post_ok("/sites", dict(BASE, name="East3696", opened_date="2026-03-01"))
        self.post_ok(
            "/forms/300a?site=1&year=2026",
            {
                "annual_average_employees": "77",
                "total_hours_worked": "123456",
                "certified_by": "Real3696",
                "certified_title": "President",
                "certified_phone": "512-555-3696",
                "certified_date": "2027-01-15",
            },
        )
        self.post_ok(
            "/forms/300a?site=3&year=2026",
            {
                "annual_average_employees": "10",
                "total_hours_worked": "20000",
                "certified_by": "",
                "certified_title": "",
                "certified_phone": "",
                "certified_date": "",
            },
        )
        self.add_case("C-N3696", 1, dict(CASE))
        self.add_case("C-S3696", 2, dict(CASE, job_title="", hire_date=""))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(3,)])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def add_case(self, number: str, site_id: int, fields: dict[str, str]) -> None:
        conn = sqlite3.connect(self.db)
        extra = {k: v for k, v in fields.items() if k != "description"}
        cols = ", ".join(extra)
        marks = ", ".join("?" for _ in extra)
        conn.execute(
            "INSERT INTO incidents(case_number, employee_name, site_id,"
            f" incident_date, description, recordable, {cols})"
            f" VALUES(?,?,?,?,?,1,{marks})",
            (
                number,
                "Hidden Worker3696",
                site_id,
                "2026-05-01",
                fields["description"],
                *extra.values(),
            ),
        )
        conn.commit()
        conn.close()

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_hand_calc_csv_and_screen_move(self) -> None:
        body = self.get_ok("/ita-board?year=2026")
        for needle in (
            "ITA board",
            "sites: 3",
            "ready: 2",
            "not ready: 1",
            "ready share: 66.67%",
            "summaries present: 2",
            "certified: 1",
            "recordable cases: 2",
            "establishment problems: 3",
            "case problems: 2",
            "=North3696",
            "South3696",
            "East3696",
            "EIN must be 9 digits",
            "/ita-board.csv?year=2026",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("Hidden Worker3696", body)

        status, _h, raw = self.c.request("GET", "/ita-board.csv?year=2026")
        self.assertTrue(status.startswith("200"), status)
        self.assertNotIn("Hidden Worker3696", raw)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4, rows)
        self.assertTrue(all(r[0] == "2026" for r in rows[1:]), rows)
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=North3696", by_site)
        self.assertEqual(by_site["'=North3696"][2], "ready", rows)
        self.assertEqual(by_site["South3696"][2], "not ready", rows)
        self.assertEqual(by_site["South3696"][4], "1", rows)
        self.assertEqual(by_site["South3696"][5], "3", rows)
        self.assertEqual(by_site["South3696"][6], "2", rows)
        self.assertEqual(by_site["East3696"][2], "ready", rows)
        self.assertEqual(by_site["East3696"][3], "present", rows)

        # Filling South3696's identity and summary on their
        # screens moves the board; its case problems remain.
        self.post_ok("/sites/2", dict(BASE, name="South3696", opened_date="2026-06-01"))
        self.post_ok(
            "/forms/300a?site=2&year=2026",
            {
                "annual_average_employees": "20",
                "total_hours_worked": "40000",
                "certified_by": "",
                "certified_title": "",
                "certified_phone": "",
                "certified_date": "",
            },
        )
        body = self.get_ok("/ita-board?year=2026")
        self.assertIn("establishment problems: 0", body)
        self.assertIn("ready: 2", body)
        self.assertIn("case problems: 2", body)
        self.assertIn("C-S3696: job title is missing", body)

    def test_no_year_and_bad_year(self) -> None:
        body = self.get_ok("/ita-board")
        self.assertIn("sites: 3", body)
        self.assertIn("ready share: undefined", body)
        self.assertIn("no year is assumed", body)
        _s, _h, raw = self.c.request("GET", "/ita-board.csv")
        self.assertIn("year is empty", raw)
        body = self.get_ok("/ita-board?year=202x")
        self.assertIn("not a valid year", body)
        self.assertNotIn("ready:", body)


if __name__ == "__main__":
    unittest.main()
