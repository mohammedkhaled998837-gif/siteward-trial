"""Custody board counts a respelled held-item site once.

Hand calculation first, as of 2027-02-10. Every item is days/90
inspected pass 2027-01-01, so cleared when assigned.
Mona192000 holds EQ-A192000 from "Alpha 192000", assigned
2027-01-20 (held 21 days), and EQ-B192000 from the same site
respelled "alpha  192000", assigned 2027-02-01 (held 9 days):
started 2, held 2, returned 0, share 0.00%, held-item sites 1,
not 2, longest EQ-A192000, 21 days. Omar192000 holds
EQ-C192000 from "Beta192000", assigned 2027-02-08 (held 2
days): started 1, held 1, sites 1. Totals: employees 2,
started 3, held 3, returned 0, returned share 0.00%. CSV
header + 2 rows, held summing to 3, Mona192000 held-item
sites 1. Returning EQ-B192000 on the equipment screen dated
2027-02-10 moves the board: held 2, returned 1, returned
share 33.33%, Mona192000 held-item sites still 1.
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


class CustodyBoardRespelledWd192000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Alpha 192000", "Beta192000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Custody Co192000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "W192000-1,Mona192000,Fitter,Alpha 192000,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W192000-2,Omar192000,Fixer,Beta192000,2026-11-02,"
            "2001-07-08,M,employee,yes\n"
        )
        self.post_ok(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster192000.csv", roster.encode())},
        )
        for item_id, site in (
            ("EQ-A192000", "Alpha 192000"),
            ("EQ-B192000", "alpha  192000"),
            ("EQ-C192000", "Beta192000"),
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
                    "inspector": "Pat192000",
                    "result": "pass",
                    "notes": "",
                },
            )
        self.assign("EQ-A192000", "W192000-1", "2027-01-20")
        self.assign("EQ-B192000", "W192000-1", "2027-02-01")
        self.assign("EQ-C192000", "W192000-2", "2027-02-08")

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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def assign(self, item_id: str, employee: str, when: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/assign",
            {"employee_id": employee, "assigned_date": when},
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_held_site_counts_once(self) -> None:
        body = self.get_ok(BOARD)
        for needle in (
            "employees: 2",
            "started: 3",
            "held: 3",
            "returned: 0",
            "returned share: 0.00%",
            "2 started · 2 held · 0 returned · 1 held-item sites",
            "EQ-A192000",
            "21 days",
        ):
            self.assertIn(needle, body)
        rows = list(
            csv.reader(io.StringIO(self.get_ok("/custody-board.csv?asof=2027-02-10")))
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(row[4]) for row in rows[1:]), 3)
        mona = next(row for row in rows[1:] if row[1] == "W192000-1")
        self.assertEqual(mona[3:8], ["2", "2", "0", "0.00%", "1"])

        self.post_ok(
            f"/equipment/{self.pk('EQ-B192000')}/return",
            {"returned_date": "2027-02-10", "note": "back192000"},
        )
        moved = self.get_ok(BOARD)
        for needle in ("held: 2", "returned: 1", "returned share: 33.33%"):
            self.assertIn(needle, moved)
        self.assertIn("2 started · 1 held · 1 returned · 1 held-item sites", moved)


if __name__ == "__main__":
    unittest.main()
