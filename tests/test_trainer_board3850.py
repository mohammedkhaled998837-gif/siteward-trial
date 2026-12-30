"""Trainer board: training records per trainer at a date.

Hand calculation first (README, Training: 1926.21(b)(2)
instruction duty sets no general validity period, so each
record's entered expiry/review or trigger date decides its
state exactly as on the training screen; no trainer quota is
prescribed, so none is assumed and the trainer wording is read
as recorded), as of 2027-02-10 with entered horizon 30 days
(expiring through 2027-03-12):
- "=Mona3850 <b>lead</b>": TR-M1 expired 2027-01-15 (26 days,
  Fall3850, W1), TR-M2 expiring 2027-03-01 (Fall3850, W2),
  TR-M3 trigger-due 2027-02-01 (Heat3850, W1), TR-M4 current
  to 2027-09-01 (Heat3850, W3), TR-M5 withdrawn, TR-M6
  superseded by TR-M4. Live 4, expired 1, trigger-due 1,
  expiring 1, current 1, in-date share (4-1-1)/4 = 50.00%,
  topics 2, workers 3, oldest expired TR-M1 2027-01-15.
- Omar3850: TR-O1 current to 2027-12-01. Live 1, share
  100.00%, topics 1, workers 1.
- "" (not recorded): TR-N1 current to 2027-08-01. Live 1,
  share 100.00%.
- Sara3850: TR-S1 trained 2027-03-01, after the date, apart.
  Live 0, share undefined.
- Gone3850: TR-G1 withdrawn only. Live 0, share undefined.
Totals: trainers 5, live 6, expired 1, trigger-due 1,
expiring 1, current 3, in-date share 4/6 = 66.67%, withdrawn
2, superseded 1, trained after as-of 1. CSV header + 5 rows,
asof and horizon in every row, formula trainer escaped.
Withdrawing TR-M1 on the training screen moves the board:
live 5, expired 0, in-date share 4/5 = 80.00%, Mona live 3,
share 2/3 = 66.67%. Without as-of/horizon the share is
undefined and the CSV is refused by name; a bad date is named
with no counts.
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
QUERY = f"?asof={ASOF}&horizon_days=30"
MONA = "=Mona3850 <b>lead</b>"


class TrainerBoard3850Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        status, _h, body = self.c.post("/sites", {"name": "Site A3850", **SITE})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        for worker in ("W1-3850", "W2-3850", "W3-3850"):
            conn.execute(
                "INSERT INTO workers(employee_id, full_name, site_id) VALUES(?,?,1)",
                (worker, f"Worker {worker}"),
            )
        records = [
            # id, worker, topic, trainer, trained, kind, expiry,
            # trigger_date, withdrawn, superseded_by
            (
                "TR-M1",
                "W1-3850",
                "Fall3850",
                MONA,
                "2026-01-15",
                "osha_calendar",
                "2027-01-15",
                "",
                0,
                "",
            ),
            (
                "TR-M2",
                "W2-3850",
                "Fall3850",
                MONA,
                "2026-03-01",
                "card_expiry",
                "2027-03-01",
                "",
                0,
                "",
            ),
            (
                "TR-M3",
                "W1-3850",
                "Heat3850",
                MONA,
                "2026-06-01",
                "trigger",
                "",
                "2027-02-01",
                0,
                "",
            ),
            (
                "TR-M4",
                "W3-3850",
                "Heat3850",
                MONA,
                "2026-09-01",
                "osha_calendar",
                "2027-09-01",
                "",
                0,
                "",
            ),
            (
                "TR-M5",
                "W1-3850",
                "Fall3850",
                MONA,
                "2026-05-01",
                "osha_calendar",
                "2027-05-01",
                "",
                1,
                "",
            ),
            (
                "TR-M6",
                "W3-3850",
                "Heat3850",
                MONA,
                "2025-09-01",
                "osha_calendar",
                "2026-09-01",
                "",
                0,
                "TR-M4",
            ),
            (
                "TR-O1",
                "W1-3850",
                "Fall3850",
                "Omar3850",
                "2026-12-01",
                "osha_calendar",
                "2027-12-01",
                "",
                0,
                "",
            ),
            (
                "TR-N1",
                "W2-3850",
                "Heat3850",
                "",
                "2026-08-01",
                "osha_calendar",
                "2027-08-01",
                "",
                0,
                "",
            ),
            (
                "TR-S1",
                "W1-3850",
                "Fall3850",
                "Sara3850",
                "2027-03-01",
                "osha_calendar",
                "2028-03-01",
                "",
                0,
                "",
            ),
            (
                "TR-G1",
                "W1-3850",
                "Fall3850",
                "Gone3850",
                "2026-05-01",
                "osha_calendar",
                "2027-05-01",
                "",
                1,
                "",
            ),
        ]
        for row in records:
            conn.execute(
                "INSERT INTO training_records(record_id, worker_id, "
                "topic, standard, training_date, trainer_or_evaluator, "
                "expiry_kind, expiry_or_review_date, trigger_event, "
                "trigger_date, evidence, withdrawn, superseded_by) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    row[0],
                    row[1],
                    row[2],
                    "1926.503",
                    row[4],
                    row[3],
                    row[5],
                    row[6],
                    "changed conditions" if row[7] else "",
                    row[7],
                    "card3850",
                    row[8],
                    row[9],
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self, query: str = QUERY) -> str:
        status, _h, body = self.c.request("GET", f"/trainer-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_counts_match_hand_calc(self) -> None:
        body = self.board()
        for text in (
            "trainers: 5",
            "live: 6",
            "expired: 1",
            "trigger-due: 1",
            "expiring: 1",
            "current: 3",
            "in-date share: 66.67%",
            "withdrawn: 2",
            "superseded: 1",
            "trained after as-of: 1",
            "=Mona3850 &lt;b&gt;lead&lt;/b&gt;",
            "50.00%",
            "TR-M1",
            "2027-01-15",
            "expired, oldest 26 days",
            "Omar3850",
            "100.00%",
            "not recorded",
            "Sara3850",
            "Gone3850",
            "undefined",
            "no live record",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<b>lead</b>", body)

    def test_csv_screen_move_and_refusals(self) -> None:
        status, _h, body = self.c.request("GET", f"/trainer-board.csv{QUERY}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r[0] == ASOF and r[1] == "30" for r in rows[1:]))
        self.assertIn("'=Mona3850 <b>lead</b>", body)
        mona = next(r for r in rows[1:] if "Mona3850" in r[2])
        self.assertEqual(mona[3:9], ["4", "1", "1", "1", "1", "50.00%"])
        self.assertEqual(mona[9:11], ["2", "3"])
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM training_records WHERE record_id='TR-M1'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/training/{pk}/withdraw", {"reason": "entered twice3850"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        body = self.board()
        for text in ("live: 5", "expired: 0", "in-date share: 80.00%", "66.67%"):
            self.assertIn(text, body)
        body = self.board("")
        self.assertIn("undefined", body)
        status, _h, body = self.c.request("GET", "/trainer-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=2027-13-40&horizon_days=30")
        self.assertIn("not a valid", body)
        self.assertNotIn("trainers: 5", body)


if __name__ == "__main__":
    unittest.main()
