"""Safety walk board: walks/findings per site as of a chosen day.

Hand calculation first (as of 2027-02-01; 1926.20(b)(2) frequent
and regular inspections by competent persons, no frequency or
deadline in the text, so dates/owners are as entered):
- "=Site A3377": walk W-A1 2027-01-04 findings F1 open due
  2027-01-20 owner Omar3377 (12 days overdue), F2 closed
  2027-01-15, F3 open due 2027-02-10 owner Sara3377, F4 withdrawn
  open due 2027-01-05 (apart); walk W-A2 2027-01-25 finding F5
  open due 2027-01-25 owner Omar3377 (7 days overdue); withdrawn
  walk W-AW 2027-01-12 finding F9 open (apart).
  Site A: walks 2, findings 4, open 3, closed 1, overdue 2,
  closed share 25.00%, latest walk 2027-01-25, oldest overdue
  due 2027-01-20.
- Site B3377: walk W-B1 2027-01-05 findings F6+F7 both closed;
  walk W-BF 2027-02-05 (after as-of, apart) finding F8 open.
  Site B: walks 1, findings 2, open 0, closed 2, overdue 0,
  closed share 100.00%, latest walk 2027-01-05.
- Site C3377: no walk. Walks 0, findings 0, share undefined.
Totals: sites 3, with a walk 2, without 1, walks 3, findings 6,
open 3, closed 3, overdue 2, closed share 50.00%, withdrawn
walks 1, withdrawn findings 1, walks after as-of 1.
CSV: header + 3 rows, formula-leading site escaped, as-of named.
Closing F1 on the safety-walk screen: open 3->2, overdue 2->1,
closed share 50.00%->66.67%.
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

SITE = {
    "street_address": "1 Dock Rd",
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
}


class WalkBoard3377Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 5)))
        for name in ("=Site A3377", "Site B3377", "Site C3377"):
            self.post_ok("/sites", {"name": name, **SITE})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def walk(self, walk_id: str, site_id: str, walk_date: str) -> int:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": walk_id,
                "site_id": site_id,
                "walk_date": walk_date,
                "walked_by": "Manager3377",
                "area": "Whole site3377",
                "notes": "",
            },
        )
        return int(
            self.sql(f"SELECT id FROM safety_walks WHERE walk_id='{walk_id}'")[0][0]
        )

    def finding(self, walk_pk: int, fid: str, due: str, owner: str = "Omar3377") -> int:
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "add_finding",
                "finding_id": fid,
                "location": f"Loc {fid}",
                "description": f"Found {fid}",
                "priority": "this week3377",
                "owner": owner,
                "action_agreed": f"Fix {fid}",
                "due_date": due,
            },
        )
        return int(
            self.sql(f"SELECT id FROM safety_findings WHERE finding_id='{fid}'")[0][0]
        )

    def close(self, walk_pk: int, fid_pk: int, closed_date: str) -> None:
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{fid_pk}",
            {
                "form": "close",
                "closed_by": "Manager3377",
                "closed_date": closed_date,
                "evidence": "Done3377",
            },
        )

    def test_walk_board(self) -> None:
        a1 = self.walk("W-A1", "1", "2027-01-04")
        f1 = self.finding(a1, "F1-3377", "2027-01-20")
        self.close(a1, self.finding(a1, "F2-3377", "2027-01-15"), "2027-01-15")
        self.finding(a1, "F3-3377", "2027-02-10", owner="Sara3377")
        f4 = self.finding(a1, "F4-3377", "2027-01-05", owner="Sara3377")
        self.post_ok(
            f"/safety-walk/{a1}/finding/{f4}",
            {
                "form": "withdraw",
                "reason": "Duplicate3377",
                "actor": "Manager3377",
                "event_date": "2027-01-11",
            },
        )
        a2 = self.walk("W-A2", "1", "2027-01-25")
        self.finding(a2, "F5-3377", "2027-01-25")
        aw = self.walk("W-AW", "1", "2027-01-12")
        self.finding(aw, "F9-3377", "2027-01-13")
        self.post_ok(
            f"/safety-walk/{aw}",
            {
                "form": "withdraw",
                "reason": "Wrong site3377",
                "actor": "Manager3377",
                "event_date": "2027-01-12",
            },
        )
        b1 = self.walk("W-B1", "2", "2027-01-05")
        self.close(b1, self.finding(b1, "F6-3377", "2027-01-06"), "2027-01-06")
        self.close(b1, self.finding(b1, "F7-3377", "2027-01-07"), "2027-01-07")
        bf = self.walk("W-BF", "2", "2027-02-05")
        self.finding(bf, "F8-3377", "2027-02-06")

        body = self.get_ok("/walk-board?asof=2027-02-01")
        for needle in (
            "Safety walk board",
            "sites: 3",
            "with a walk: 2",
            "without a walk: 1",
            "walks: 3",
            "findings: 6",
            "open: 3",
            "closed: 3",
            "overdue: 2",
            "closed share: 50.00%",
            "withdrawn walks: 1",
            "withdrawn findings: 1",
            "walks after as-of: 1",
            "latest walk 2027-01-25",
            "oldest overdue due 2027-01-20 (12 days overdue)",
            "Omar3377: 2 overdue",
            "closed share: 25.00%",
            "closed share: 100.00%",
            "Site C3377",
            "no walk recorded",
            "closed share: undefined",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Safety walk board</a>"), 1)
        self.assertNotIn("F8-3377", body)
        self.assertNotIn("F9-3377", body)

        status, _h, text = self.c.request("GET", "/walk-board.csv?asof=2027-02-01")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=Site A3377", by_site)
        a = by_site["'=Site A3377"]
        self.assertEqual(a[0], "2027-02-01")
        self.assertEqual(a[2:9], ["2", "4", "3", "1", "2", "25.00%", "2027-01-25"])
        self.assertEqual(by_site["Site C3377"][7], "undefined")

        # Bad as-of named, no counts.
        bad = self.get_ok("/walk-board?asof=not-a-date")
        self.assertIn("not-a-date", bad)
        self.assertNotIn("findings: 6", bad)

        # Closing on the register screen moves the board.
        self.close(a1, f1, "2027-02-01")
        body = self.get_ok("/walk-board?asof=2027-02-01")
        self.assertIn("open: 2", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("closed share: 66.67%", body)
