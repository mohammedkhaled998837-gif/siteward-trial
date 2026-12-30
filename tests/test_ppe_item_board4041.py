"""PPE item board: PPE issues per item as recorded.

Hand calculation first (README, PPE issues: 29 CFR
1926.95(a)/(c) and 1926.96; no replacement interval, item
quota, or share target is assumed), as of 2027-02-10:
- =Gloves4041 <b>: G1 site1 2027-01-01 +30 due 2027-01-31
  overdue; G2 site2 2027-01-11 +30 due 2027-02-10 due
  today; G3 site1 2027-02-01 +30 due 2027-03-03 in date;
  G4 withdrawn; G5 issued 2027-02-20 after. Live 3,
  overdue 1, due today 1, in date 1, not-overdue share
  66.67%, workers 3, sites 2, issuers 2, specifications 2,
  latest live G3 in date 9 days before, oldest overdue
  due 2027-01-31.
- Hard hat4041: H1 2027-01-20 +60 due 2027-03-21 in date;
  H2 returned; H3 replaced by H4 issued 2027-02-05 +30
  due 2027-03-07 in date. Live 2, in date 2, share
  100.00%, replaced 1, returned 1, workers 2, sites 2,
  issuers 1, latest live H4 in date 5 days before.
- Mask4041: issued 2027-02-20 only, after. Live 0, share
  undefined, no live issue by then.
Totals: items 3, live issues 5, overdue 1, due today 1,
in date 3, not-overdue share 80.00%, withdrawn 1,
replaced 1, returned 1, issued after as-of 2.
CSV header + 3 rows, asof in every row, formula item
escaped. Issuing Mask4041 on 2027-02-09 +30 due
2027-03-11 moves the board: live 6, in date 4,
not-overdue share 83.33%.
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
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
GLOVES = "=Gloves4041 <b>"


class PpeItemBoard4041Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A4041", "Site B4041"):
            self.post_ok("/sites", {"name": name, **SITE})
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,?)",
            [
                ("W4041-A", "Ana4041", 1),
                ("W4041-B", "Ben4041", 2),
                ("W4041-C", "Cleo4041", 1),
                ("W4041-D", "Dan4041", 2),
            ],
        )
        conn.commit()
        conn.close()
        self.issue(
            "G1-4041",
            "W4041-A",
            GLOVES,
            "Size M4041",
            "2027-01-01",
            "Store1-4041",
            "30",
        )
        self.issue(
            "G2-4041",
            "W4041-B",
            GLOVES,
            "Size L4041",
            "2027-01-11",
            "Store2-4041",
            "30",
        )
        self.issue(
            "G3-4041",
            "W4041-C",
            GLOVES,
            "Size M4041",
            "2027-02-01",
            "Store1-4041",
            "30",
        )
        self.issue(
            "G4-4041",
            "W4041-D",
            GLOVES,
            "Size L4041",
            "2027-01-05",
            "Store1-4041",
            "30",
        )
        self.post_ok(
            f"/ppe/{self.pk('G4-4041')}",
            {
                "form": "withdraw",
                "reason": "wrong size4041",
                "actor": "Lead4041",
                "event_date": "2027-01-06",
            },
        )
        self.issue(
            "G5-4041",
            "W4041-D",
            GLOVES,
            "Size L4041",
            "2027-02-20",
            "Store1-4041",
            "30",
        )
        self.issue(
            "H1-4041",
            "W4041-A",
            "Hard hat4041",
            "Type I4041",
            "2027-01-20",
            "Store1-4041",
            "60",
        )
        self.issue(
            "H2-4041",
            "W4041-D",
            "Hard hat4041",
            "Type I4041",
            "2027-01-20",
            "Store1-4041",
            "30",
        )
        self.post_ok(
            f"/ppe/{self.pk('H2-4041')}",
            {
                "form": "return",
                "returned_date": "2027-02-01",
                "reason": "job done4041",
                "actor": "Lead4041",
            },
        )
        self.issue(
            "H3-4041",
            "W4041-B",
            "Hard hat4041",
            "Type I4041",
            "2027-01-05",
            "Store1-4041",
            "30",
        )
        self.post_ok(
            f"/ppe/{self.pk('H3-4041')}",
            {
                "form": "replace",
                "new_issue_id": "H4-4041",
                "specification": "Type I4041",
                "issued_date": "2027-02-05",
                "issued_by": "Store1-4041",
                "replacement_interval_days": "30",
                "reason": "cracked4041",
            },
        )
        self.issue(
            "M1-4041",
            "W4041-B",
            "Mask4041",
            "Half4041",
            "2027-02-20",
            "Store1-4041",
            "30",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def pk(self, issue_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM ppe_issues WHERE issue_id='{issue_id}'")[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def issue(
        self,
        issue_id: str,
        worker: str,
        item: str,
        spec: str,
        issued: str,
        issuer: str,
        interval: str,
    ) -> None:
        self.post_ok(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": worker,
                "item": item,
                "specification": spec,
                "issued_date": issued,
                "issued_by": issuer,
                "replacement_interval_days": interval,
                "notes": "",
            },
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/ppe-item-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "PPE item board",
            "items: 3",
            "live issues: 5",
            "overdue: 1",
            "due today: 1",
            "in date: 3",
            "not-overdue share: 80.00%",
            "withdrawn: 1",
            "replaced: 1",
            "returned: 1",
            "issued after as-of: 2",
            "66.67%",
            "100.00%",
            "undefined",
            "&lt;b&gt;",
            "G3-4041",
            "9 days",
            "H4-4041",
            "2027-01-31",
            "no live issue by then",
            "/ppe-item-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/ppe-item-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Gloves4041", text)
        self.issue(
            "M2-4041",
            "W4041-A",
            "Mask4041",
            "Half4041",
            "2027-02-09",
            "Store1-4041",
            "30",
        )
        moved = self.board()
        self.assertIn("live issues: 6", moved)
        self.assertIn("in date: 4", moved)
        self.assertIn("not-overdue share: 83.33%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("not-overdue share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live issues:", bad)
        _status, _h, text = self.c.request("GET", "/ppe-item-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
