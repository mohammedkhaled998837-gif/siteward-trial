"""Custody board: equipment held per worker at an entered date.

Hand calculation first (README, equipment register: assignment
refused while an item is failed, overdue, or never inspected;
1926.20(b)(2) equipment inspected frequently and regularly by
designated competent persons, no holding period named, so no
return deadline is assumed), as of 2027-02-10. Every item is
days/90 inspected pass 2027-01-01, so cleared when assigned:
- =W3731 <b>Ana3731</b>: EQ-1 assigned 2027-01-20 returned
  2027-02-05 (returned by then); EQ-2 assigned 2027-01-25
  still out (held, 16 days); EQ-3 assigned 2027-02-01
  returned 2027-02-20, after the date, so held then (9 days).
  Started 3, held 2, returned 1, returned share 33.33%, held
  items on 2 sites, longest held EQ-2, 16 days.
- W2-3731 Ben3731: EQ-4 assigned 2027-02-08 still out (held,
  2 days); EQ-5 assigned 2027-02-15, after the date, apart.
  Started 1, held 1, returned 0, share 0.00%, sites 1.
- W3-3731 Cid3731: nothing assigned. Started 0, share
  undefined.
Totals: employees 3, started 4, held 3, returned 1, returned
share 25.00%, starting after as-of 1. CSV header + 3 rows,
asof in every row, formula employee id escaped. Returning
EQ-2 on the equipment screen dated 2027-02-10 moves the
board: held 2, returned 2, returned share 50.00%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class CustodyBoard3731Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3731", "Site B3731"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Custody Co3731",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "=W3731,<b>Ana3731</b>,Fitter,Site A3731,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W2-3731,Ben3731,Fitter,Site A3731,2026-11-02,"
            "2001-07-08,M,employee,yes\n"
            "W3-3731,Cid3731,Fitter,Site B3731,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        for item_id, site in (
            ("EQ-1", "Site A3731"),
            ("EQ-2", "Site A3731"),
            ("EQ-3", "Site B3731"),
            ("EQ-4", "Site A3731"),
            ("EQ-5", "Site A3731"),
        ):
            self.post_ok(
                "/equipment",
                {
                    "item_id": item_id,
                    "kind": "harness",
                    "description": f"Kit {item_id}",
                    "site": site,
                    "basis": "days",
                    "interval_days": "90",
                },
            )
            self.post_ok(
                f"/equipment/{self.pk(item_id)}/inspect",
                {
                    "inspection_date": "2027-01-01",
                    "inspector": "Pat3731",
                    "result": "pass",
                    "notes": "",
                },
            )
        self.assign("EQ-1", "=W3731", "2027-01-20")
        self.give_back("EQ-1", "2027-02-05")
        self.assign("EQ-2", "=W3731", "2027-01-25")
        self.assign("EQ-3", "=W3731", "2027-02-01")
        self.give_back("EQ-3", "2027-02-20")
        self.assign("EQ-4", "W2-3731", "2027-02-08")
        self.assign("EQ-5", "W2-3731", "2027-02-15")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def pk(self, item_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id=?", (item_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def post_ok(self, path, fields, files=None) -> None:
        status, _h, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def assign(self, item_id: str, employee: str, when: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/assign",
            {"employee_id": employee, "assigned_date": when},
        )

    def give_back(self, item_id: str, when: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/return",
            {"returned_date": when, "note": "back3731"},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/custody-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Custody board",
            "employees: 3",
            "started: 4",
            "held: 3",
            "returned: 1",
            "returned share: 25.00%",
            "starting after as-of: 1",
            "33.33%",
            "0.00%",
            "undefined",
            "&lt;b&gt;Ana3731&lt;/b&gt;",
            "EQ-2",
            "16 days",
            "/custody-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/custody-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=W3731", text)
        self.give_back("EQ-2", "2027-02-10")
        moved = self.board()
        self.assertIn("held: 2", moved)
        self.assertIn("returned: 2", moved)
        self.assertIn("returned share: 50.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("returned share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("started:", bad)
        _status, _h, text = self.c.request("GET", "/custody-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
