"""Case board: incident cases per site at an entered date.

Hand calculation first (29 CFR 1904.7 general recording
criteria; outcome G death / H days away / I restriction / J
other, DART = H+I, K/L day counts with the 180-day combined
cap, exactly as the log figures already read them), as of
2027-02-10:
- Site A3632: C-A1 H, 10 days away + 5 restricted; C-A2 I,
  7 restricted days; C-A3 J other recordable; C-A4 undecided
  since 2027-01-20; C-A5 decided not recordable; C-A6
  withdrawn recordable H; C-A7 dated 2027-03-01, after the
  as-of date, no count. Live 5, recordable 3, DART 2, G 0,
  H 1, I 1, J 1, K 10, L 12, DART share 2/3 = 66.67%,
  undecided 1 (oldest C-A4, 2027-01-20), not recordable 1,
  withdrawn 1.
- Site B3632: C-B1 J only. Live 1, recordable 1, DART 0,
  share 0.00%.
- Site C3632: no case, live 0, share undefined.
- Site =D3632: one withdrawn case only, live 0, withdrawn 1,
  share undefined.
Totals: sites 4, live 6, recordable 4, DART 2, DART share
2/4 = 50.00%, G 0, H 1, I 1, J 2, K 10, L 12, undecided 1,
not recordable 1, withdrawn 2, after as-of 1.
CSV: header + 4 rows, asof in every row, formula-leading site
escaped, no employee name anywhere. Withdrawing C-B1 on the
case screen moves the board: live 5, recordable 3, DART
share 2/3 = 66.67%, withdrawn 3.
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
QUERY = f"?asof={ASOF}"


class CaseBoard3632Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3632", "Site B3632", "Site C3632", "=D3632"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        # case_number, site, date, decided, recordable, outcome,
        # days_away, restricted, restriction_days, withdrawn
        cases = [
            ("C-A1", 1, "2027-01-05", 1, 1, "H", 10, 1, 5, 0),
            ("C-A2", 1, "2027-01-12", 1, 1, "I", 0, 1, 7, 0),
            ("C-A3", 1, "2027-01-15", 1, 1, "J", 0, 0, 0, 0),
            ("C-A4", 1, "2027-01-20", 0, None, "", 0, 0, 0, 0),
            ("C-A5", 1, "2027-01-22", 1, 0, "", 0, 0, 0, 0),
            ("C-A6", 1, "2027-01-25", 1, 1, "H", 3, 0, 0, 1),
            ("C-A7", 1, "2027-03-01", 1, 1, "H", 4, 0, 0, 0),
            ("C-B1", 2, "2027-02-01", 1, 1, "J", 0, 0, 0, 0),
            ("C-D1", 4, "2027-01-08", 1, 1, "J", 0, 0, 0, 1),
        ]
        for (
            number,
            site,
            when,
            decided,
            recordable,
            outcome,
            away,
            restr,
            rdays,
            wd,
        ) in cases:
            conn.execute(
                "INSERT INTO incidents(case_number, employee_name, site_id,"
                " incident_date, description, decided, recordable, outcome,"
                " days_away, restricted, restriction_days, withdrawn)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    number,
                    f"Worker {number}",
                    site,
                    when,
                    f"Case {number}",
                    decided,
                    recordable,
                    outcome,
                    away,
                    restr,
                    rdays,
                    wd,
                ),
            )
        conn.commit()
        conn.close()

    def board(self, query: str = QUERY) -> str:
        status, _h, body = self.c.request("GET", f"/case-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return body

    def test_board_matches_hand_calculation(self) -> None:
        body = self.board()
        for text in (
            "sites: 4",
            "live: 6",
            "recordable: 4",
            "DART: 2",
            "DART share: 50.00%",
            "G: 0",
            "H: 1",
            "I: 1",
            "J: 2",
            "K days away: 10",
            "L restricted days: 12",
            "undecided: 1",
            "not recordable: 1",
            "withdrawn: 2",
            "after as-of: 1",
            "Site A3632",
            "66.67%",
            "C-A4",
            "2027-01-20",
            "undefined",
        ):
            self.assertIn(text, body)
        self.assertNotIn("Worker C-A1", body)

    def test_csv_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/case-board.csv{QUERY}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        self.assertIn("'=D3632", body)
        self.assertNotIn("Worker", body)
        conn = sqlite3.connect(self.db)
        case_id = conn.execute(
            "SELECT id FROM incidents WHERE case_number='C-B1'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/incidents/{case_id}/withdraw", {"reason": "Duplicate entry3632"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        moved = self.board()
        for text in ("live: 5", "recordable: 3", "DART share: 66.67%", "withdrawn: 3"):
            self.assertIn(text, moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("DART share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("asof", bad)
        self.assertNotIn("recordable: 4", bad)
        _status, _h, body = self.c.request("GET", "/case-board.csv")
        self.assertIn("asof", body)
        self.assertNotIn("Site A3632", body)


if __name__ == "__main__":
    unittest.main()
