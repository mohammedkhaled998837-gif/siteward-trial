"""Signer board: job hazard analysis signings per signer.

Hand calculation first (README, Job hazard analyses: OSHA's
JHA guidance says review the analysis and update it as the
job changes; revising a signed analysis starts a new draft
revision that must be reviewed and signed again; no signer
quota or current-share target is assumed), as of 2027-02-10:
- =Mona4007 <b>lead</b>: JHA-A4007 site 1 signed 2027-01-20,
  still the current signed revision; JHA-B4007 site 2 signed
  2027-02-01, then revised 2027-02-05 so that signing is
  superseded; JHA-H4007 site 1 signed 2027-01-25 then the
  analysis withdrawn. Live 2, still current 1, superseded 1,
  withdrawn 1, current share 50.00%, sites 2, analyses 2,
  latest JHA-B4007 2027-02-01, 9 days before, oldest still
  current JHA-A4007 since 2027-01-20, 21 days.
- Karim4007: JHA-D4007 signed 2027-02-08 and JHA-E4007
  signed 2027-02-09, both still current. Live 2, current 2,
  share 100.00%, latest JHA-E4007 1 day before, oldest
  current JHA-D4007, 2 days.
- Sara4007: JHA-F4007 signed 2027-02-20 only, after.
  Live 0, share undefined, no live signing by then.
Totals: signers 3, live signings 4, still current 3,
superseded 1, withdrawn 1, after as-of 1, current share
75.00%. CSV header + 3 rows, asof in every row, formula
signer escaped. Revising JHA-E4007 on the screen moves the
board: still current 2, superseded 2, share 50.00%.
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
MONA = "=Mona4007 <b>lead</b>"


class SignerBoard4007Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 2, 10)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A4007", "Site B4007"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Signer Co4007",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.a = self.signed("JHA-A4007", 1, MONA, "2027-01-20")
        self.h = self.signed("JHA-H4007", 1, MONA, "2027-01-25")
        self.post_ok(
            f"/jha/{self.h}",
            {
                "form": "withdraw",
                "reason": "Task paused4007",
                "actor": "Ann4007",
                "event_date": "2027-01-26",
            },
        )
        self.b = self.signed("JHA-B4007", 2, MONA, "2027-02-01")
        self.revise(self.b, "2027-02-05")
        self.d = self.signed("JHA-D4007", 1, "Karim4007", "2027-02-08")
        self.e = self.signed("JHA-E4007", 1, "Karim4007", "2027-02-09")
        # Record Sara on her own day: a review/sign/revise dated
        # after today is refused, so she cannot be entered on
        # 2027-02-10; the board is still read as of 2027-02-10.
        self.today = date(2027, 2, 20)
        self.f = self.signed("JHA-F4007", 2, "Sara4007", "2027-02-20")
        self.today = date(2027, 2, 10)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        # A save redirects; 200 is the refusal page, not success.
        self.assertTrue(status.startswith("303"), (path, status, body[:400]))

    def signed(self, jha_id: str, site_id: int, signer: str, when: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": str(site_id),
                "task": f"Task {jha_id}",
                "location": "Bay4007",
                "prepared_by": "Dina4007",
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
                "step": "Isolate4007",
                "hazard": "Start-up4007",
                "control_kind": "engineering",
                "controls": "Lock4007",
                "responsible": "Nadia4007",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Vera4007",
                "review_date": when,
                "review_notes": "Walked4007",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": signer, "sign_date": when},
        )
        return pk

    def revise(self, pk: int, when: str) -> None:
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "Job changed4007",
                "revised_by": "Rana4007",
                "revised_date": when,
                "review_due_date": "2027-08-04",
            },
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/signer-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_matches_hand_calculation(self) -> None:
        body = self.board()
        for text in (
            "signers: 3",
            "live signings: 4",
            "still current: 3",
            "superseded: 1",
            "withdrawn: 1",
            "after as-of: 1",
            "current share: 75.00%",
            (
                "2 live signings · 1 still current · 1 superseded · "
                "1 withdrawn · 0 after as-of · 2 sites · 2 analyses"
            ),
            "JHA-B4007 at Site B4007 on 2027-02-01, 9 days before",
            "oldest still current JHA-A4007 since 2027-01-20, 21 days",
            "Karim4007",
            "JHA-E4007 at Site A4007 on 2027-02-09, 1 days before",
            "oldest still current JHA-D4007 since 2027-02-08, 2 days",
            "Sara4007",
            "undefined",
            "no live signing by then",
            "=Mona4007 &lt;b&gt;lead&lt;/b&gt;",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<b>lead</b>", body)

    def test_csv_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/signer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        mona = next(r for r in rows if "Mona4007" in r[1])
        self.assertEqual(mona[1], "'=Mona4007 <b>lead</b>")
        self.assertEqual(mona[2:8], ["2", "1", "1", "1", "0", "50.00%"])
        # No as-of: share undefined, CSV refused by name, bad
        # date named with no counts.
        self.assertIn("current share: undefined", self.board(""))
        status, _h, body = self.c.request("GET", "/signer-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("live signings:", body)
        # Revising a current signing on screen moves the board.
        self.revise(self.e, "2027-02-10")
        body = self.board()
        self.assertIn("still current: 2", body)
        self.assertIn("superseded: 2", body)
        self.assertIn("current share: 50.00%", body)


if __name__ == "__main__":
    unittest.main()
