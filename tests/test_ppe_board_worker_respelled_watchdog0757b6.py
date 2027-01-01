"""PPE board counts a respelled overdue worker once.

Hand calculation first, as of 2027-02-10, site Alpha7576.
Workers at Alpha7576: W7576-A "Mona 7576", W7576-B the same
worker respelled "mona  7576", W7576-C "Omar7576".
- Hard hat to W7576-A issued 2027-01-01, interval 30, due
  2027-01-31, overdue 10 days.
- Gloves to W7576-B issued 2027-01-05, interval 30, due
  2027-02-04, overdue 6 days.
- Boots to Omar7576 issued 2027-02-01, interval 30, due
  2027-03-03, in date.
Expected: sites 1, live 3, overdue 2, due today 0, in date 1,
not-overdue share 1/3 = 33.33%, oldest overdue due 2027-01-31,
overdue workers names "Mona 7576 (2 overdue)" exactly once
(first recorded spelling), never split 1+1. CSV: header + 2
rows (site + no site recorded), Alpha7576 workers cell
"Mona 7576 (2)". Returning the gloves on the PPE screen
(2027-02-10) moves the board: live 2, overdue 1, returned 1,
share 50.00%, "Mona 7576 (1 overdue)".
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
from tests.test_ppe_board3449 import SITE

ASOF = "2027-02-10"


class PpeBoardWorkerRespelledTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok("/sites", {"name": "Alpha7576", **SITE})
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,?)",
            [
                ("W7576-A", "Mona 7576", 1),
                ("W7576-B", "mona  7576", 1),
                ("W7576-C", "Omar7576", 1),
            ],
        )
        conn.commit()
        conn.close()
        self.issue("PPE-7576-1", "W7576-A", "Hard hat", "2027-01-01", "30")
        self.issue("PPE-7576-2", "W7576-B", "Gloves", "2027-01-05", "30")
        self.issue("PPE-7576-3", "W7576-C", "Boots", "2027-02-01", "30")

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
                "specification": "As issued7576",
                "issued_date": issued,
                "issued_by": "Store7576",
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

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/ppe-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_respelled_worker_counted_once(self) -> None:
        body = self.board()
        self.assertIn("sites: 1", body)
        self.assertIn("live: 3", body)
        self.assertIn("overdue: 2", body)
        self.assertIn("due today: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("not-overdue share: 33.33%", body)
        self.assertIn("2027-01-31", body)
        self.assertEqual(body.count("Mona 7576 (2 overdue)"), 1)
        self.assertNotIn("mona  7576", body)
        status, _h, text = self.c.request("GET", f"/ppe-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        by_site = {row[1]: row for row in rows[1:]}
        alpha = by_site["Alpha7576"]
        self.assertEqual(alpha[2:7], ["3", "2", "0", "1", "33.33%"])
        self.assertEqual(alpha[9], "Mona 7576 (2)")
        self.post_ok(
            f"/ppe/{self.pk('PPE-7576-2')}",
            {
                "form": "return",
                "returned_date": "2027-02-10",
                "reason": "Job done7576",
                "actor": "Dina7576",
            },
        )
        body = self.board()
        self.assertIn("live: 2", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("returned: 1", body)
        self.assertIn("not-overdue share: 50.00%", body)
        self.assertEqual(body.count("Mona 7576 (1 overdue)"), 1)


if __name__ == "__main__":
    unittest.main()
