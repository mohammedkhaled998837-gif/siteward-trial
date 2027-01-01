"""Reviser board: JHA revisions per reviser.

Hand calculation first (README, Job hazard analyses: OSHA's
JHA guidance says review the analysis and update it as the
job changes; revising a signed analysis starts a new draft
revision that must be reviewed and signed again; no reviser
quota or completion target is assumed), as of 2027-02-10:
- =Mona3992 <b>lead</b>: JHA-A3992 site 1 revised 2027-01-22,
  reviewed and signed again by 2027-01-25; JHA-B3992 site 2
  revised 2027-02-01, not signed again; JHA-H3992 site 1
  revised 2027-01-25 then the analysis withdrawn. Live 2,
  signed again 1, still open 1, withdrawn 1, signed-again
  share 50.00%, sites 2, analyses 2, latest JHA-B3992
  2027-02-01, 9 days before, oldest still open JHA-B3992
  waiting 9 days.
- Karim3992: JHA-D3992 revised 2027-02-08 still open,
  JHA-E3992 revised 2027-02-09 and signed again 2027-02-10.
  Live 2, signed again 1, still open 1, share 50.00%,
  latest JHA-E3992 1 day before, oldest open waiting 2 days.
- Sara3992: JHA-F3992 revised 2027-02-20 only, after.
  Live 0, share undefined, no live revision by then.
Totals: revisers 3, live revisions 4, signed again 2, still
open 2, withdrawn 1, after as-of 1, signed-again share
50.00%. CSV header + 3 rows, asof in every row, formula
reviser escaped. Reviewing and signing JHA-B3992 on the
screen moves the board: signed again 3, still open 1, share
75.00%.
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
MONA = "=Mona3992 <b>lead</b>"


class ReviserBoard3992Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 2, 10)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A3992", "Site B3992"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Reviser Co3992",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.a = self.revised("JHA-A3992", 1, MONA, "2027-01-22")
        self.sign_again(self.a, "2027-01-24", "2027-01-25")
        self.h = self.revised("JHA-H3992", 1, MONA, "2027-01-25")
        self.post_ok(
            f"/jha/{self.h}",
            {
                "form": "withdraw",
                "reason": "Task paused3992",
                "actor": "Ann3992",
                "event_date": "2027-01-26",
            },
        )
        self.b = self.revised("JHA-B3992", 2, MONA, "2027-02-01")
        self.d = self.revised("JHA-D3992", 1, "Karim3992", "2027-02-08")
        self.e = self.revised("JHA-E3992", 1, "Karim3992", "2027-02-09")
        self.sign_again(self.e, "2027-02-10", "2027-02-10")
        # Record Sara on her own day: a review/sign/revise dated
        # after today is refused, so she cannot be entered on
        # 2027-02-10; the board is still read as of 2027-02-10.
        self.today = date(2027, 2, 20)
        self.f = self.revised("JHA-F3992", 2, "Sara3992", "2027-02-20")
        self.today = date(2027, 2, 10)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        # A save redirects; 200 is the refusal page, not success.
        self.assertTrue(status.startswith("303"), (path, status, body[:400]))

    def revised(self, jha_id: str, site_id: int, by: str, when: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": str(site_id),
                "task": f"Task {jha_id}",
                "location": "Bay3992",
                "prepared_by": "Dina3992",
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
                "step": "Isolate3992",
                "hazard": "Start-up3992",
                "control_kind": "engineering",
                "controls": "Lock3992",
                "responsible": "Nadia3992",
            },
        )
        self.sign_again(pk, "2027-01-06", "2027-01-07")
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "Job changed3992",
                "revised_by": by,
                "revised_date": when,
                "review_due_date": "2027-08-04",
            },
        )
        return pk

    def sign_again(self, pk: int, review: str, sign: str) -> None:
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Vera3992",
                "review_date": review,
                "review_notes": "Walked3992",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Dina3992", "sign_date": sign},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/reviser-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_matches_hand_calculation(self) -> None:
        body = self.board()
        for text in (
            "revisers: 3",
            "live revisions: 4",
            "signed again: 2",
            "still open: 2",
            "withdrawn: 1",
            "after as-of: 1",
            "signed-again share: 50.00%",
            (
                "2 live revisions · 1 signed again · 1 still open · "
                "1 withdrawn · 0 after as-of · 2 sites · 2 analyses"
            ),
            "JHA-B3992 at Site B3992 on 2027-02-01, 9 days before",
            "oldest still open JHA-B3992 since 2027-02-01, waiting 9 days",
            "Karim3992",
            "JHA-E3992 at Site A3992 on 2027-02-09, 1 days before",
            "oldest still open JHA-D3992 since 2027-02-08, waiting 2 days",
            "Sara3992",
            "undefined",
            "no live revision by then",
            "=Mona3992 &lt;b&gt;lead&lt;/b&gt;",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<b>lead</b>", body)

    def test_csv_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/reviser-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        mona = next(r for r in rows if "Mona3992" in r[1])
        self.assertEqual(mona[1], "'=Mona3992 <b>lead</b>")
        self.assertEqual(mona[2:8], ["2", "1", "1", "1", "0", "50.00%"])
        # No as-of: share undefined, CSV refused by name, bad
        # date named with no counts.
        self.assertIn("signed-again share: undefined", self.board(""))
        status, _h, body = self.c.request("GET", "/reviser-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("live revisions:", body)
        # Signing the open revision on screen moves the board.
        self.sign_again(self.b, "2027-02-10", "2027-02-10")
        body = self.board()
        self.assertIn("signed again: 3", body)
        self.assertIn("still open: 1", body)
        self.assertIn("signed-again share: 75.00%", body)


if __name__ == "__main__":
    unittest.main()
