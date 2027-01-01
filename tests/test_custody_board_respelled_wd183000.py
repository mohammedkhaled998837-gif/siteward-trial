"""Custody board counts a respelled held-item site once.

Hand calculation first, as of 2027-02-10. Sites "Alpha 183000"
and "Beta183000" are recorded, workers W183000 Mona183000 and
W2-183000 Omar183000. Every item is days/90 inspected pass
2027-01-01, so cleared when assigned. EQ-A183000 at
"Alpha 183000" assigned to Mona 2027-01-20, held 21 days.
EQ-B183000 at the same site respelled "alpha  183000" assigned
to Mona 2027-02-01, held 9 days. EQ-C183000 at "Beta183000"
assigned to Omar 2027-02-08, held 2 days. Expected: employees
2, started 3, held 3, returned 0, returned share 0.00%; Mona
started 2, held 2, returned 0, share 0.00%, held-item sites 1
(not 2 for one respelled site), longest held EQ-A183000 since
2027-01-20, 21 days; Omar held-item sites 1. CSV header + 2
rows, held summing to 3, Mona row held_item_sites 1. Returning
EQ-B183000 on the equipment screen dated 2027-02-10 moves the
board: held 2, returned 1, returned share 33.33%, Mona share
50.00%, her held-item sites still 1.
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

BOARD = "/custody-board?asof=2027-02-10"


class CustodyBoardRespelledWd183000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Alpha 183000", "Beta183000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Custody Co183000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "W183000,Mona183000,Fitter,Alpha 183000,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W2-183000,Omar183000,Fitter,Beta183000,2026-11-02,"
            "2001-07-08,M,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        for item_id, site in (
            ("EQ-A183000", "Alpha 183000"),
            ("EQ-B183000", "alpha  183000"),
            ("EQ-C183000", "Beta183000"),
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
                    "inspector": "Pat183000",
                    "result": "pass",
                    "notes": "",
                },
            )
        self.assign("EQ-A183000", "W183000", "2027-01-20")
        self.assign("EQ-B183000", "W183000", "2027-02-01")
        self.assign("EQ-C183000", "W2-183000", "2027-02-08")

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

    def board(self) -> str:
        status, _h, body = self.c.request("GET", BOARD)
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_held_site_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "employees: 2",
            "started: 3",
            "held: 3",
            "returned: 0",
            "returned share: 0.00%",
            "2 started · 2 held · 0 returned · 1 held-item sites",
            "EQ-A183000 since 2027-01-20, 21 days",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", "/custody-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[4]) for r in rows[1:]), 3)
        mona = [r for r in rows[1:] if r[1] == "W183000"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0][7], "1")
        self.post_ok(
            f"/equipment/{self.pk('EQ-B183000')}/return",
            {"returned_date": "2027-02-10", "note": "back183000"},
        )
        moved = self.board()
        self.assertIn("held: 2", moved)
        self.assertIn("returned: 1", moved)
        self.assertIn("returned share: 33.33%", moved)
        self.assertIn("50.00%", moved)
        self.assertIn("2 started · 1 held · 1 returned · 1 held-item sites", moved)


if __name__ == "__main__":
    unittest.main()
