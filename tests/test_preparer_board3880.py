"""Preparer board: job hazard analyses per preparer at a date.

Hand calculation first (README, Job hazard analyses: OSHA's
guidance to select the job, analyze its steps, and review the
analysis as the job changes; no source sets a review period,
so each analysis's entered review-due date decides overdue
exactly as on the JHA screens, and no preparer quota is
assumed), as of 2027-02-10:
- "=Mona3880 <x>": JHA-M1 signed, prepared 2027-01-05, due
  2027-01-20 (overdue 21 days), 2 steps, site A; JHA-M2 draft,
  prepared 2027-02-01, due 2027-02-10 (due today), 1 step,
  site B; JHA-M3 reviewed, prepared 2027-01-15, due
  2027-03-01, 3 steps, site A; JHA-M4 withdrawn; JHA-M5
  prepared 2027-03-01, after the date, apart. Live 2 (draft not counted), draft 1,
  reviewed 1, signed 1, overdue 1, due today 1, signed share
  1/2 = 50.00%, sites 2, steps 6, oldest overdue JHA-M1 due
  2027-01-20, latest live JHA-M2 prepared 9 days before.
- Omar3880: JHA-O1 signed, prepared 2027-01-20, due
  2027-06-01, 1 step, site A. Live 1, signed share 100.00%,
  sites 1, steps 1, latest 21 days before.
- Sara3880: JHA-S1 withdrawn only. Live 0, share undefined.
- Lina3880: JHA-L1 prepared 2027-03-05, after, apart. Live 0,
  share undefined.
Totals: preparers 4, live 3, draft 1, reviewed 1, signed 2,
overdue 1, due today 1, signed share 2/3 = 66.67%, steps 7,
withdrawn 2, prepared after as-of 2. CSV header + 4 rows, asof
in every row, formula preparer escaped. Withdrawing JHA-M1 on
the JHA screen moves the board: live 2, overdue 0, signed
share 1/2 = 50.00%, Mona signed share 0/1 = 0.00%. Without
as-of the share is undefined and the CSV is refused by name; a
bad date is named with no counts.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_gfci_board3529 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
MONA = "=Mona3880 <x>"


class PreparerBoard3880Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3880", "Site B3880"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        rows = [
            # id, site, preparer, prepared, due, status, steps
            ("JHA-M1", 1, MONA, "2027-01-05", "2027-01-20", "signed", 2),
            ("JHA-M2", 2, MONA, "2027-02-01", "2027-02-10", "draft", 1),
            ("JHA-M3", 1, MONA, "2027-01-15", "2027-03-01", "reviewed", 3),
            ("JHA-M4", 1, MONA, "2027-01-10", "2027-04-01", "withdrawn", 1),
            ("JHA-M5", 1, MONA, "2027-03-01", "2027-06-01", "draft", 1),
            ("JHA-O1", 1, "Omar3880", "2027-01-20", "2027-06-01", "signed", 1),
            ("JHA-S1", 1, "Sara3880", "2027-01-12", "2027-05-01", "withdrawn", 1),
            ("JHA-L1", 2, "Lina3880", "2027-03-05", "2027-06-01", "draft", 1),
        ]
        for jha_id, site, preparer, prepared, due, status, steps in rows:
            cur = conn.execute(
                "INSERT INTO job_hazard_analyses(jha_id, site_id, task, "
                "prepared_by, prepared_date, review_due_date, status) "
                "VALUES(?,?,?,?,?,?,?)",
                (jha_id, site, f"Task {jha_id}", preparer, prepared, due, status),
            )
            for n in range(1, steps + 1):
                conn.execute(
                    "INSERT INTO jha_steps(jha_id, step_no, step, hazard, "
                    "control_kind, controls) VALUES(?,?,?,?,?,?)",
                    (cur.lastrowid, n, f"step {n}", "hazard", "ppe", "gloves"),
                )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/preparer-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_counts_match_hand_calc(self) -> None:
        body = self.board()
        for text in (
            "preparers: 4",
            "live: 3",
            "draft: 1",
            "reviewed: 1",
            "signed: 2",
            "overdue review: 1",
            "due today: 1",
            "signed share: 66.67%",
            "steps: 7",
            "withdrawn: 2",
            "prepared after as-of: 2",
            "=Mona3880 &lt;x&gt;",
            "50.00%",
            "JHA-M1",
            "2027-01-20",
            "overdue 21 days",
            "JHA-M2",
            "9 days before",
            "Omar3880",
            "100.00%",
            "Sara3880",
            "Lina3880",
            "undefined",
            "no live analysis",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<x>", body.replace("&lt;x&gt;", ""))

    def test_csv_screen_move_and_refusals(self) -> None:
        status, _h, body = self.c.request("GET", f"/preparer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3880 <x>", body)
        mona = next(r for r in rows[1:] if "Mona3880" in r[1])
        self.assertEqual(mona[2:10], ["2", "1", "1", "1", "1", "1", "50.00%", "2"])
        self.assertEqual(mona[10], "6")
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM job_hazard_analyses WHERE jha_id='JHA-M1'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/jha/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice3880",
                "actor": "Lead3880",
                "event_date": "2027-02-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        body = self.board()
        for text in (
            "live: 2",
            "overdue review: 0",
            "signed share: 50.00%",
            "0.00%",
        ):
            self.assertIn(text, body)
        body = self.board("")
        self.assertIn("undefined", body)
        status, _h, body = self.c.request("GET", "/preparer-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=2027-13-40")
        self.assertIn("not a valid", body)
        self.assertNotIn("preparers: 4", body)


if __name__ == "__main__":
    unittest.main()
