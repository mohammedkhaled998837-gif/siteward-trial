"""Company board: companies per entered date.

Hand calculation first, as of 2027-02-10. Companies: OwnCo3646
(own), =SubA3646, SubB3646 (engagement ended 2027-01-31),
SubC3646 (ended 2027-03-01, after as-of, so active then).
Currently assigned workers hired by then: OwnCo 1 (North),
=SubA 2 (North+South, latest hire 2027-02-01), SubB 1 (South,
still assigned to an ended company), SubC 1 (North) = 5 dated
assigned; shares 20.00/40.00/20.00/20.00%. Apart: 1 hired after
as-of (=SubA); unassigned and missing-hire-date workers count
apart (none in this fixture — roster import refuses blank
company/hire cells by line). Totals: companies 4, active 3,
ended 1, own 1, subcontractor 3, ended with workers 1, assigned
dated workers 5, unassigned 0, hired after as-of 1, missing
hire date 0. CSV header + 4 rows, asof every row, formula
company escaped. Reassigning C1 to SubB on the companies
screen moves SubB to 2 workers, share 2/5 = 40.00%, SubC to 0.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type,"
    "company,day_to_day_supervised\n"
    "OWN1,Omar3646,Carpenter,North3646,2026-06-01,employee,OwnCo3646,yes\n"
    "A1,Ali3646,Welder,North3646,2026-07-01,subcontractor,=SubA3646,yes\n"
    "A2,Ana3646,Fitter,South3646,2027-02-01,subcontractor,=SubA3646,yes\n"
    "A3,Aya3646,Fitter,North3646,2027-03-01,subcontractor,=SubA3646,yes\n"
    "B1,Ben3646,Electrician,South3646,2026-08-01,subcontractor,SubB3646,no\n"
    "C1,Cid3646,Rigger,North3646,2026-09-01,subcontractor,SubC3646,yes\n"
)


class CompanyBoard3646Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "OwnCo3646",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Nadia3646",
                "safety_manager_since": "2027-01-01",
            },
        )
        for name in ("North3646", "South3646"):
            self.post_ok("/sites", {"name": name, **SITE})
        for name, kind in (
            ("OwnCo3646", "own"),
            ("=SubA3646", "subcontractor"),
            ("SubB3646", "subcontractor"),
            ("SubC3646", "subcontractor"),
        ):
            self.post_ok(
                "/companies",
                {"name": name, "kind": kind, "contact": "c", "scope": "work"},
            )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        self.assertIn("6 added", body, (status, body[-400:]))
        sub_b = self.sql("SELECT id FROM companies WHERE name='SubB3646'")[0][0]
        self.post_ok(
            f"/companies/{sub_b}/end",
            {"ended_date": "2027-01-31", "reason": "package done3646"},
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE companies SET ended_date='2027-03-01',"
            " ended_reason='later3646' WHERE name='SubC3646'"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple = ()) -> list:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/company-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_matches_hand_calc(self) -> None:
        body = self.board()
        for text in (
            "companies: 4",
            "active: 3",
            "ended: 1",
            "own: 1",
            "subcontractor: 3",
            "ended with workers: 1",
            "assigned dated workers: 5",
            "unassigned: 0",
            "hired after as-of: 1",
            "missing hire date: 0",
            "=SubA3646",
            "40.00%",
            "20.00%",
            "2027-02-01",
            "ended 2027-01-31",
            "still assigned",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<SubA", body)

    def test_csv_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/company-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=SubA3646", [r[1] for r in rows[1:]])
        sub_b = self.sql("SELECT id FROM companies WHERE name='SubB3646'")[0][0]
        self.post_ok(f"/companies/{sub_b}/assign", {"employee_id": "C1"})
        body = self.board()
        self.assertIn("assigned dated workers: 5", body)
        self.assertIn("40.00%", body)

    def test_no_asof_bad_asof_csv_refused(self) -> None:
        body = self.board("")
        self.assertIn("companies: 4", body)
        self.assertIn("undefined", body)
        body = self.board("?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("assigned dated workers:", body)
        _status, _h, body = self.c.request("GET", "/company-board.csv")
        self.assertIn("asof is empty", body)


if __name__ == "__main__":
    unittest.main()
