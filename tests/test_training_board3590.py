"""Training board: live records per site at an entered date.

Hand calculation first (29 CFR 1926.21(b)(2) instruction duty;
no validity period assumed, expiry/trigger as entered), as of
2027-02-10 with entered horizon 30 days (expiring through
2027-03-12):
- Site A3590: TR-A1 expired 2027-01-15 (26 days), TR-A2
  expiring 2027-03-01, TR-A3 trigger-due 2027-02-01, TR-A4
  current to 2027-09-01, TR-A5 withdrawn, TR-A6 superseded,
  TR-A7 trained 2027-03-01 after as-of, no count. Live 4,
  expired 1, trigger-due 1, expiring 1, current 1, in-date
  share (4-1-1)/4 = 50.00%, oldest expired TR-A1 2027-01-15.
- Site B3590: TR-B1 current to 2027-12-01. Live 1, share
  100.00%.
- Site C3590: no record, live 0, share undefined.
- Site =D3590: one withdrawn record only, live 0, withdrawn
  1, share undefined.
- TR-U1 belongs to a worker with no site: unassigned 1, in no
  site count.
Totals: sites 4, live 5, expired 1, trigger-due 1, expiring 1,
current 2, in-date share 3/5 = 60.00%, withdrawn 2,
superseded 1, trained after as-of 1, unassigned 1.
CSV: header + 4 rows, asof and horizon in every row,
formula-leading site escaped. Withdrawing TR-A1 on the
training screen moves the board: live 4, expired 0, in-date
share 3/4 = 75.00%, Site A3590 share 2/3 = 66.67%.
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


class TrainingBoard3590Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3590", "Site B3590", "Site C3590", "=D3590"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        workers = [
            ("W-A3590", 1),
            ("W-B3590", 2),
            ("W-D3590", 4),
            ("W-U3590", None),
        ]
        for employee_id, site_id in workers:
            conn.execute(
                "INSERT INTO workers(employee_id, full_name, site_id) VALUES(?,?,?)",
                (employee_id, f"Worker {employee_id}", site_id),
            )
        records = [
            # id, worker, trained, kind, expiry, trigger_date,
            # withdrawn, superseded_by
            (
                "TR-A1",
                "W-A3590",
                "2026-01-15",
                "osha_calendar",
                "2027-01-15",
                "",
                0,
                "",
            ),
            ("TR-A2", "W-A3590", "2026-03-01", "card_expiry", "2027-03-01", "", 0, ""),
            ("TR-A3", "W-A3590", "2026-06-01", "trigger", "", "2027-02-01", 0, ""),
            (
                "TR-A4",
                "W-A3590",
                "2026-09-01",
                "osha_calendar",
                "2027-09-01",
                "",
                0,
                "",
            ),
            (
                "TR-A5",
                "W-A3590",
                "2026-05-01",
                "osha_calendar",
                "2027-05-01",
                "",
                1,
                "",
            ),
            (
                "TR-A6",
                "W-A3590",
                "2025-09-01",
                "osha_calendar",
                "2026-09-01",
                "",
                0,
                "TR-A4",
            ),
            (
                "TR-A7",
                "W-A3590",
                "2027-03-01",
                "osha_calendar",
                "2028-03-01",
                "",
                0,
                "",
            ),
            (
                "TR-B1",
                "W-B3590",
                "2026-12-01",
                "osha_calendar",
                "2027-12-01",
                "",
                0,
                "",
            ),
            (
                "TR-D1",
                "W-D3590",
                "2026-05-01",
                "osha_calendar",
                "2027-05-01",
                "",
                1,
                "",
            ),
            (
                "TR-U1",
                "W-U3590",
                "2026-12-01",
                "osha_calendar",
                "2027-12-01",
                "",
                0,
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
                    "Fall protection",
                    "1926.503",
                    row[2],
                    "Trainer3590",
                    row[3],
                    row[4],
                    "changed conditions" if row[5] else "",
                    row[5],
                    "card3590",
                    row[6],
                    row[7],
                ),
            )
        conn.commit()
        conn.close()

    def board(self, query: str = QUERY) -> str:
        status, _h, body = self.c.request("GET", f"/training-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_counts_match_hand_calc(self) -> None:
        body = self.board()
        for text in (
            "sites: 4",
            "live: 5",
            "expired: 1",
            "trigger-due: 1",
            "expiring: 1",
            "current: 2",
            "in-date share: 60.00%",
            "withdrawn: 2",
            "superseded: 1",
            "trained after as-of: 1",
            "unassigned: 1",
            "Site A3590",
            "50.00%",
            "TR-A1",
            "2027-01-15",
            "100.00%",
            "undefined",
        ):
            self.assertIn(text, body)

    def test_csv_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/training-board.csv{QUERY}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF and r[1] == "30" for r in rows[1:]))
        self.assertIn("'=D3590", body)
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM training_records WHERE record_id='TR-A1'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/training/{pk}/withdraw", {"reason": "entered twice3590"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        body = self.board()
        self.assertIn("live: 4", body)
        self.assertIn("expired: 0", body)
        self.assertIn("in-date share: 75.00%", body)
        self.assertIn("66.67%", body)

    def test_no_asof_and_bad_inputs(self) -> None:
        body = self.board("")
        self.assertIn("live: 6", body)
        self.assertIn("undefined", body)
        self.assertNotIn("expired:", body)
        body = self.board("?asof=10-02-2027&horizon_days=30")
        self.assertIn("10-02-2027", body)
        self.assertNotIn("live:", body)
        body = self.board(f"?asof={ASOF}&horizon_days=-1")
        self.assertIn("horizon_days", body)
        self.assertNotIn("live:", body)
        status, _h, body = self.c.request("GET", "/training-board.csv")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("asof is empty", body)


if __name__ == "__main__":
    unittest.main()
