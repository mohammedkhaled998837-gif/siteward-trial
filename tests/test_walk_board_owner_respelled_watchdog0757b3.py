"""Walk board counts a respelled overdue owner once.

Hand calculation first, as of 2027-02-10, site Alpha757, walk
W-757 on 2027-01-04: F-A757 open due 2027-01-20 owner "Mona 757"
(21 days overdue); F-B757 open due 2027-02-01 owner same person
respelled "mona  757" (9 days overdue); F-C757 open due
2027-02-05 owner Omar757 (5 days overdue); F-D757 closed
2027-01-15 owner Sara757. Expected sites 1, walks 1, findings 4,
open 3, closed 1, overdue 3, closed share 25.00%, latest walk
2027-01-04, oldest overdue due 2027-01-20 (21 days). Overdue
owners: "Mona 757: 2 overdue" once, "Omar757: 1 overdue", no
respelled second mona line. CSV header + 1 row 1/4/3/1/3 share
25.00%. Closing F-B757 on 2027-02-10: open 2, overdue 2, closed
2, share 50.00%, "Mona 757: 1 overdue" once.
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
from tests.test_walk_board3377 import SITE

BOARD = "/walk-board?asof=2027-02-10"


class WalkBoardOwnerRespelledWatchdog0757b3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok("/sites", {"name": "Alpha757", **SITE})
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "W-757",
                "site_id": "1",
                "walk_date": "2027-01-04",
                "walked_by": "Manager757",
                "area": "Whole site757",
                "notes": "",
            },
        )
        self.walk_pk = self.pk("safety_walks", "walk_id", "W-757")
        self.finding("F-A757", "2027-01-20", "Mona 757")
        self.f_b = self.finding("F-B757", "2027-02-01", "mona  757")
        self.finding("F-C757", "2027-02-05", "Omar757")
        f_d = self.finding("F-D757", "2027-01-15", "Sara757")
        self.close(f_d, "2027-01-15")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def pk(self, table: str, column: str, value: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            f"SELECT id FROM {table} WHERE {column}=?", (value,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def finding(self, fid: str, due: str, owner: str) -> int:
        self.post_ok(
            f"/safety-walk/{self.walk_pk}",
            {
                "form": "add_finding",
                "finding_id": fid,
                "location": f"Loc {fid}",
                "description": f"Found {fid}",
                "priority": "this week757",
                "owner": owner,
                "action_agreed": f"Fix {fid}",
                "due_date": due,
            },
        )
        return self.pk("safety_findings", "finding_id", fid)

    def close(self, fid_pk: int, closed_date: str) -> None:
        self.post_ok(
            f"/safety-walk/{self.walk_pk}/finding/{fid_pk}",
            {
                "form": "close",
                "closed_by": "Manager757",
                "closed_date": closed_date,
                "evidence": "Done757",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_overdue_owner_counted_once(self) -> None:
        body = self.get_ok(BOARD)
        for needle in (
            "sites: 1",
            "with a walk: 1",
            "walks: 1",
            "findings: 4",
            "open: 3",
            "closed: 1",
            "overdue: 3",
            "closed share: 25.00%",
            "latest walk 2027-01-04",
            "oldest overdue due 2027-01-20 (21 days overdue)",
            "Mona 757: 2 overdue",
            "Omar757: 1 overdue",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 757: 2 overdue"), 1)
        self.assertNotIn("mona  757", body)

        status, _h, text = self.c.request("GET", "/walk-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(
            rows[1][2:9], ["1", "4", "3", "1", "3", "25.00%", "2027-01-04"]
        )

        self.close(self.f_b, "2027-02-10")
        body = self.get_ok(BOARD)
        self.assertIn("open: 2", body)
        self.assertIn("overdue: 2", body)
        self.assertIn("closed share: 50.00%", body)
        self.assertEqual(body.count("Mona 757: 1 overdue"), 1)
        self.assertNotIn("mona  757", body)
