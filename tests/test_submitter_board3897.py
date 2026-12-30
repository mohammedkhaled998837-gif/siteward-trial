"""Submitter board: submitted inspection rounds per submitter.

Hand calculation first (README, Inspection plan / rounds:
29 CFR 1926.20(b)(2) frequent and regular inspections by
designated competent persons; no review deadline or submitter
quota is assumed), as of 2027-02-10:
- =Mona3897 <b>lead</b>: round A site A submitted 2027-01-20,
  returned 2027-01-22; round B site B submitted 2027-02-01,
  awaiting; round C site A submitted 2027-02-15, after.
  Live 2, awaiting 1, returned 1, superseded 0, returned
  share 50.00%, sites 2, areas 2, latest 2027-02-01 area
  Yard3897, 9 days before, oldest awaiting Yard3897 waiting
  9 days.
- Omar3897: rounds D and E site A submitted 2027-02-08 and
  2027-02-09, both awaiting. Live 2, awaiting 2, returned 0,
  share 0.00%, latest 2027-02-09, 1 day before.
- Sara3897: round F submitted 2027-02-20 only, after.
  Live 0, share undefined, no live submission by then.
Totals: submitters 3, live submissions 4, awaiting review 3,
returned 1, superseded 0, withdrawn 0, after as-of 2,
returned share 25.00%. CSV header + 3 rows, asof in every
row, formula submitter escaped. Returning Omar3897's round E
on the screen moves the board: awaiting 2, returned 2,
returned share 50.00%.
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
MONA = "=Mona3897 <b>lead</b>"


class SubmitterBoard3897Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 20)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A3897", "Site B3897"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Submitter Co3897",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.rounds: dict[str, int] = {}
        self.submit("A", 1, "North3897", MONA, date(2027, 1, 20))
        self.today = date(2027, 1, 22)
        self.post_ok(
            f"/inspections/{self.rounds['A']}/return",
            {"reason": "photos missing3897", "returned_by": "Lead3897"},
        )
        self.submit("B", 2, "Yard3897", MONA, date(2027, 2, 1))
        self.submit("D", 1, "Gate3897", "Omar3897", date(2027, 2, 8))
        self.submit("E", 1, "Store3897", "Omar3897", date(2027, 2, 9))
        self.submit("C", 1, "North3897", MONA, date(2027, 2, 15))
        self.submit("F", 2, "Yard3897", "Sara3897", date(2027, 2, 20))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def submit(
        self, key: str, site_id: int, area: str, submitter: str, day: date
    ) -> None:
        self.today = day
        headers = self.post_ok(
            "/inspections",
            {
                "site_id": str(site_id),
                "inspection_date": day.isoformat(),
                "inspector": "Inspector3897",
                "area": area,
                "status": "done",
                "notes": "",
            },
        )
        pk = int(headers["Location"].rsplit("/", 1)[1])
        self.rounds[key] = pk
        self.post_ok(f"/inspections/{pk}/submit", {"submitted_by": submitter})

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/submitter-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Submitter board",
            "submitters: 3",
            "live submissions: 4",
            "awaiting review: 3",
            "returned: 1",
            "superseded: 0",
            "withdrawn: 0",
            "after as-of: 2",
            "returned share: 25.00%",
            "50.00%",
            "0.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "Yard3897",
            "9 days",
            "no live submission by then",
            "/submitter-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/submitter-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3897", text)
        self.today = date(2027, 2, 10)
        self.post_ok(
            f"/inspections/{self.rounds['E']}/return",
            {"reason": "area wrong3897", "returned_by": "Lead3897"},
        )
        moved = self.board()
        self.assertIn("awaiting review: 2", moved)
        self.assertIn("returned: 2", moved)
        self.assertIn("returned share: 50.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("returned share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live submissions:", bad)
        _status, _h, text = self.c.request("GET", "/submitter-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
