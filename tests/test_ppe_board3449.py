"""PPE board: live issues per site at an entered date.

Hand calculation first (29 CFR 1926.95(a)/(c) and 1926.96; no
paragraph sets a replacement interval, so it stays the one entered
per issue and the board is read at a date the manager enters),
as of 2027-02-10:
- Site A3449: hard hat issued 2027-01-01 interval 30, due
  2027-01-31, overdue 10 days; gloves 2027-01-11 + 30 due
  2027-02-10, due today; boots 2027-02-01 + 30 due 2027-03-03,
  in date; vest withdrawn; helmet issued 2027-02-20 is after the
  as-of date and enters no count. Live 3, overdue 1, due today 1,
  in date 1, not-overdue share 2/3 = 66.67%, withdrawn 1,
  oldest overdue due 2027-01-31, Ana3449 has 1 overdue.
- Site B3449: hat 2027-01-20 + 60 due 2027-03-21 in date;
  goggles returned. Live 1, in date 1, share 100.00%, returned 1.
- Site C3449: no issue, live 0, share undefined.
- Site =D3449: one withdrawn issue only, live 0, withdrawn 1,
  share undefined.
- Worker with no site recorded: mask 2027-01-01 + 10 due
  2027-01-11, overdue 30 days. Live 1, overdue 1, share 0.00%.
Totals: sites 4, live 5, overdue 2, due today 1, in date 2,
not-overdue share 3/5 = 60.00%, withdrawn 2, returned 1,
replaced 0, issued after as-of 1.
CSV: header + 5 rows (4 sites + no site recorded), asof in every
row, the formula-leading site escaped.
Replacing the overdue hard hat on the PPE screen (new issue
2027-02-10 + 30, due 2027-03-12) moves the board: overdue 1,
replaced 1, live still 5.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
ASOF = "2027-02-10"


class PpeBoard3449Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3449", "Site B3449", "Site C3449", "=D3449"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,?)",
            [
                ("W3449-A", "Ana3449", 1),
                ("W3449-B", "Ben3449", 1),
                ("W3449-C", "Cleo3449", 2),
                ("W3449-D", "Eve3449", 4),
                ("W3449-N", "Dan3449", None),
            ],
        )
        conn.commit()
        conn.close()
        self.issue("PPE-A1-3449", "W3449-A", "Hard hat", "2027-01-01", "30")
        self.issue("PPE-A2-3449", "W3449-A", "Gloves", "2027-01-11", "30")
        self.issue("PPE-A3-3449", "W3449-B", "Safety-toe boots", "2027-02-01", "30")
        self.issue("PPE-A4-3449", "W3449-B", "Vest", "2027-01-05", "30")
        self.issue("PPE-A5-3449", "W3449-B", "Helmet", "2027-02-20", "30")
        self.issue("PPE-B1-3449", "W3449-C", "Hard hat", "2027-01-20", "60")
        self.issue("PPE-B2-3449", "W3449-C", "Goggles", "2027-01-20", "30")
        self.issue("PPE-D1-3449", "W3449-D", "Gloves", "2027-01-05", "30")
        self.issue("PPE-N1-3449", "W3449-N", "Mask", "2027-01-01", "10")
        self.post_ok(
            f"/ppe/{self.pk('PPE-A4-3449')}",
            {
                "form": "withdraw",
                "reason": "Wrong size3449",
                "actor": "Dina3449",
                "event_date": "2027-01-06",
            },
        )
        self.post_ok(
            f"/ppe/{self.pk('PPE-D1-3449')}",
            {
                "form": "withdraw",
                "reason": "Wrong site3449",
                "actor": "Dina3449",
                "event_date": "2027-01-06",
            },
        )
        self.post_ok(
            f"/ppe/{self.pk('PPE-B2-3449')}",
            {
                "form": "return",
                "returned_date": "2027-02-01",
                "reason": "Job done3449",
                "actor": "Dina3449",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def issue(
        self, issue_id: str, worker: str, item: str, issued: str, interval: str
    ) -> None:
        self.post_ok(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": worker,
                "item": item,
                "specification": "As issued3449",
                "issued_date": issued,
                "issued_by": "Store3449",
                "replacement_interval_days": interval,
                "notes": "",
            },
        )

    def pk(self, issue_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM ppe_issues WHERE issue_id=?", (issue_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/ppe-board?asof={ASOF}")
        self.assertIn("PPE board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("live: 5", body)
        self.assertIn("overdue: 2", body)
        self.assertIn("due today: 1", body)
        self.assertIn("in date: 2", body)
        self.assertIn("not-overdue share: 60.00%", body)
        self.assertIn("withdrawn: 2", body)
        self.assertIn("returned: 1", body)
        self.assertIn("replaced: 0", body)
        self.assertIn("issued after as-of: 1", body)
        self.assertIn("66.67%", body)
        self.assertIn("100.00%", body)
        self.assertIn("0.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3449", body)
        self.assertIn("no site recorded", body)
        self.assertIn("2027-01-31", body)
        self.assertIn("Ana3449", body)

        rows = list(csv.reader(io.StringIO(self.get_ok(f"/ppe-board.csv?asof={ASOF}"))))
        self.assertEqual(len(rows), 6)  # header + 4 sites + no site
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3449", flat)
        self.assertIn("66.67%", flat)
        self.assertIn("undefined", flat)

        self.post_ok(
            f"/ppe/{self.pk('PPE-A1-3449')}",
            {
                "form": "replace",
                "new_issue_id": "PPE-A6-3449",
                "specification": "Type I, size M",
                "issued_date": "2027-02-10",
                "issued_by": "Store3449",
                "replacement_interval_days": "30",
                "reason": "Cracked3449",
            },
        )
        body = self.get_ok(f"/ppe-board?asof={ASOF}")
        self.assertIn("live: 5", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("replaced: 1", body)
        self.assertIn("not-overdue share: 80.00%", body)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/ppe-board")
        self.assertIn("Enter the as-of date", body)
        self.assertNotIn("overdue: 2", body)
        # No date read yet: no not-overdue share is shown.
        self.assertNotIn("100.00%", body)
        self.assertIn("undefined", body)
        body = self.get_ok("/ppe-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/ppe-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertIn("No counts are shown", body)
