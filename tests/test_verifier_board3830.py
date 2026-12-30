"""Verifier board: verified closures per verifier at a date.

Hand calculation first (README, Actions: closing requires
evidence and who verified it; a rejected fix reopens with the
reason; no verification quota or on-time target is assumed),
as of 2027-02-10, read at the end of the entered date:
- =Mona3830 <b>lead</b>: Guard3830 site A due 2027-02-05
  closed 2027-02-03 (on time); Rail3830 site B due 2027-02-01
  closed 2027-02-06 (late); Ladder3830 site A due 2027-02-20
  closed 2027-02-08 then withdrawn (apart); Crane3830 site A
  due 2027-02-25 closed 2027-02-15 (after, apart). Standing
  verified 2, on time 1, late 1, on-time share 50.00%,
  sites 2, owners 2, latest Rail3830 2027-02-06, 4 days.
- Omar3830: Sign3830 site A due 2027-02-09 closed 2027-02-09
  (on time). Verified 1, share 100.00%, latest Sign3830,
  1 day before.
- Sara3830: Gate3830 site B due 2027-02-28 closed 2027-02-20
  only, after the date. Verified 0, share undefined, no
  verified closure by then.
Totals: verifiers 3, verified closures 3, on time 2, late 1,
on-time share 66.67%, withdrawn 1, after as-of 2. CSV header
+ 3 rows, asof in every row, formula verifier escaped.
Restoring Ladder3830 on the action screen moves the board:
verified 4, on time 3, share 75.00%.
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
MONA = "=Mona3830 <b>lead</b>"


class VerifierBoard3830Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = [date(2027, 1, 20)]
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today[0]))
        for name in ("Site A3830", "Site B3830"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Verifier Co3830",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.close("Guard3830", 1, "Ana3830", "2027-02-05", "2027-02-03", MONA)
        self.close("Rail3830", 2, "Ben3830", "2027-02-01", "2027-02-06", MONA)
        self.ladder = self.close(
            "Ladder3830", 1, "Ana3830", "2027-02-20", "2027-02-08", MONA
        )
        self.post_ok(f"/actions/{self.ladder}/withdraw", {"reason": "duplicate3830"})
        self.close("Crane3830", 1, "Ana3830", "2027-02-25", "2027-02-15", MONA)
        self.close("Sign3830", 1, "Cid3830", "2027-02-09", "2027-02-09", "Omar3830")
        self.close("Gate3830", 2, "Ben3830", "2027-02-28", "2027-02-20", "Sara3830")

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

    def close(self, title, site_id, owner, due, closed, verifier) -> int:
        self.today[0] = date(2027, 1, 20)
        self.post_ok(
            "/actions/new",
            {
                "title": title,
                "site_id": str(site_id),
                "owner": owner,
                "due_date": due,
            },
        )
        pk = int(self.sql("SELECT MAX(id) FROM actions")[0][0])
        self.today[0] = date.fromisoformat(closed)
        self.post_ok(
            f"/actions/{pk}",
            {
                "form": "close",
                "evidence_note": f"{title} evidence3830",
                "verified_by": verifier,
            },
        )
        return pk

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/verifier-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Verifier board",
            "verifiers: 3",
            "verified closures: 3",
            "on time: 2",
            "late: 1",
            "withdrawn: 1",
            "after as-of: 2",
            "on-time share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "Rail3830",
            "4 days",
            "Sign3830",
            "no verified closure by then",
            "/verifier-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/verifier-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3830", text)
        self.post_ok(f"/actions/{self.ladder}/restore", {})
        moved = self.board()
        self.assertIn("verified closures: 4", moved)
        self.assertIn("on time: 3", moved)
        self.assertIn("on-time share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("on-time share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("verified closures:", bad)
        _status, _h, text = self.c.request("GET", "/verifier-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
