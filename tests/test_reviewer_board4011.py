"""Reviewer board: JHA reviews per reviewer.

Hand calculation first (README, Job hazard analyses: OSHA's
JHA guidance; a draft must be reviewed by a named reviewer
before sign-off; no reviewer quota or signed-share target
is assumed), as of 2027-02-10:
- =Mona4011 <b>lead</b>: JHA-A4011 site 1 reviewed
  2027-01-20, signed 2027-01-22; JHA-B4011 site 2 reviewed
  2027-02-01, awaiting sign-off; JHA-H4011 site 1 reviewed
  2027-01-25 then the analysis withdrawn. Live 2, signed 1,
  awaiting sign-off 1, withdrawn 1, signed share 50.00%,
  sites 2, analyses 2, latest JHA-B4011 2027-02-01, 9 days
  before, oldest awaiting JHA-B4011 waiting 9 days.
- Karim4011: JHA-D4011 reviewed 2027-02-08 awaiting;
  JHA-E4011 reviewed 2027-02-09, signed 2027-02-10. Live 2,
  signed 1, awaiting 1, share 50.00%, latest JHA-E4011 1 day
  before, oldest awaiting waiting 2 days.
- Sara4011: JHA-F4011 reviewed 2027-02-20 only, after.
  Live 0, share undefined, no live review by then.
Totals: reviewers 3, live reviews 4, signed 2, awaiting
sign-off 2, withdrawn 1, after as-of 1, signed share
50.00%. CSV header + 3 rows, asof in every row, formula
reviewer escaped. Signing JHA-B4011 on the screen moves
the board: signed 3, awaiting 1, share 75.00%.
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
MONA = "=Mona4011 <b>lead</b>"


class ReviewerBoard4011Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 2, 10)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A4011", "Site B4011"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Reviewer Co4011",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.a = self.reviewed("JHA-A4011", 1, MONA, "2027-01-20")
        self.sign(self.a, "2027-01-22")
        self.h = self.reviewed("JHA-H4011", 1, MONA, "2027-01-25")
        self.post_ok(
            f"/jha/{self.h}",
            {
                "form": "withdraw",
                "reason": "Task paused4011",
                "actor": "Ann4011",
                "event_date": "2027-01-26",
            },
        )
        self.b = self.reviewed("JHA-B4011", 2, MONA, "2027-02-01")
        self.d = self.reviewed("JHA-D4011", 1, "Karim4011", "2027-02-08")
        self.e = self.reviewed("JHA-E4011", 1, "Karim4011", "2027-02-09")
        self.sign(self.e, "2027-02-10")
        # Record Sara on her own day: a review/sign/revise dated
        # after today is refused, so she cannot be entered on
        # 2027-02-10; the board is still read as of 2027-02-10.
        self.today = date(2027, 2, 20)
        self.f = self.reviewed("JHA-F4011", 2, "Sara4011", "2027-02-20")
        self.today = date(2027, 2, 10)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        # A save redirects; 200 is the refusal page, not success.
        self.assertTrue(status.startswith("303"), (path, status, body[:400]))

    def reviewed(self, jha_id: str, site_id: int, by: str, when: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": str(site_id),
                "task": f"Task {jha_id}",
                "location": "Bay4011",
                "prepared_by": "Dina4011",
                "prepared_date": "2027-01-04",
                "review_due_date": "2027-07-04",
            },
        )
        conn = sqlite3.connect(self.db)
        pk = int(
            conn.execute(
                "SELECT id FROM job_hazard_analyses WHERE jha_id=?", (jha_id,)
            ).fetchone()[0]
        )
        conn.close()
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "add_step",
                "step": "Isolate4011",
                "hazard": "Start-up4011",
                "control_kind": "engineering",
                "controls": "Lock4011",
                "responsible": "Nadia4011",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": by,
                "review_date": when,
                "review_notes": "Walked4011",
            },
        )
        return pk

    def sign(self, pk: int, when: str) -> None:
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Dina4011", "sign_date": when},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/reviewer-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_matches_hand_calculation(self) -> None:
        body = self.board()
        for text in (
            "reviewers: 3",
            "live reviews: 4",
            "signed: 2",
            "awaiting sign-off: 2",
            "withdrawn: 1",
            "after as-of: 1",
            "signed share: 50.00%",
            (
                "2 live reviews · 1 signed · 1 awaiting sign-off · "
                "1 withdrawn · 0 after as-of · 2 sites · 2 analyses"
            ),
            "JHA-B4011 at Site B4011 on 2027-02-01, 9 days before",
            "oldest awaiting sign-off JHA-B4011 since 2027-02-01, waiting 9 days",
            "Karim4011",
            "JHA-E4011 at Site A4011 on 2027-02-09, 1 days before",
            "oldest awaiting sign-off JHA-D4011 since 2027-02-08, waiting 2 days",
            "Sara4011",
            "undefined",
            "no live review by then",
            "=Mona4011 &lt;b&gt;lead&lt;/b&gt;",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<b>lead</b>", body)

    def test_csv_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/reviewer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        mona = next(r for r in rows if "Mona4011" in r[1])
        self.assertEqual(mona[1], "'=Mona4011 <b>lead</b>")
        self.assertEqual(mona[2:8], ["2", "1", "1", "1", "0", "50.00%"])
        self.assertIn("signed share: undefined", self.board(""))
        status, _h, body = self.c.request("GET", "/reviewer-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("live reviews:", body)
        self.sign(self.b, "2027-02-10")
        body = self.board()
        self.assertIn("signed: 3", body)
        self.assertIn("awaiting sign-off: 1", body)
        self.assertIn("signed share: 75.00%", body)
