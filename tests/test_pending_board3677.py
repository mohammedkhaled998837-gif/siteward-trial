"""Pending-import board: waiting uploads per kind at a date.

Hand calculation first (README, Import: every error reported at
once with line numbers; a file with errors imports nothing —
0 imported — unless the manager explicitly confirms importing
only the valid rows; each upload waiting for that confirmation
is its own pending file; no confirmation deadline is assumed).

Uploads through the Import screen, each with one valid row and
one row naming an unknown site, so each waits pending:
- 2027-04-01 roster "=Roster3677 <x>.csv" (comma): held.
- 2027-04-03 roster "roster-semi3677.csv" (semicolon): held.
- 2027-04-05 hours "hours3677.csv" (comma): confirmed on the
  Import screen, so settled (content cleared; no settled date
  is stored, so the board claims none).
- 2027-04-12 roster "roster-late3677.csv": held, after as-of.

Read as of 2027-04-10:
- roster: uploads 2, held 2, settled 0, held share 100.00%,
  oldest held =Roster3677 <x>.csv uploaded 2027-04-01 waiting
  9 days, held semicolon files 1.
- hours: uploads 1, held 0, settled 1, held share 0.00%.
Totals: kinds 2, uploads 3, held 2, settled 1, held share
2/3 = 66.67%, uploaded after as-of 1. As of 2027-03-31 no
upload had arrived: uploads 0, after as-of 4, share undefined.
CSV header + 2 rows, asof in every row, formula file name
escaped. Confirming the oldest roster file on the Import
screen moves the board: held 1, settled 2, held share 33.33%.
"""

import csv
import io
import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ASOF = "2027-04-10"
ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "E3677A,Ana3677,Carpenter,Board3677 Site,2027-01-04,employee\n"
    "E3677B,Ben3677,Carpenter,No Such Site3677,2027-01-04,employee\n"
)
ROSTER_SEMI = (
    "employee_id;full_name;job_title;site;hire_date;employment_type\n"
    "E3677C;Cid3677;Carpenter;Board3677 Site;2027-01-04;employee\n"
    "E3677D;Dee3677;Carpenter;No Such Site3677;2027-01-04;employee\n"
)
ROSTER_LATE = (
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "E3677E,Eli3677,Carpenter,Board3677 Site,2027-01-04,employee\n"
    "E3677F,Fay3677,Carpenter,No Such Site3677,2027-01-04,employee\n"
)
HOURS = (
    "site,period_start,period_end,hours_worked\n"
    "Board3677 Site,2027-04-01,2027-04-07,40\n"
    "No Such Site3677,2027-04-01,2027-04-07,40\n"
)


class PendingBoard3677Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = [date(2027, 4, 1)]
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today[0]))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3677 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mgr3677",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Board3677 Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.oldest_id = self.upload_pending(
            "/import/roster", ROSTER, "=Roster3677 <x>.csv"
        )
        self.today[0] = date(2027, 4, 3)
        self.upload_pending("/import/roster", ROSTER_SEMI, "roster-semi3677.csv")
        self.today[0] = date(2027, 4, 5)
        hours_id = self.upload_pending("/import/hours", HOURS, "hours3677.csv")
        self.post_ok(f"/import/confirm/{hours_id}", {})
        self.today[0] = date(2027, 4, 12)
        self.upload_pending("/import/roster", ROSTER_LATE, "roster-late3677.csv")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(
        self,
        path: str,
        fields: dict[str, str],
        files: dict[str, tuple[str, bytes]] | None = None,
    ) -> str:
        status, _h, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def upload_pending(self, path: str, text: str, filename: str) -> str:
        body = self.post_ok(
            path,
            {"encoding": "utf-8"},
            files={"file": (filename, text.encode())},
        )
        self.assertIn("0 imported", body)
        match = re.search(r"/import/confirm/(\d+)", body)
        self.assertIsNotNone(match, body[-400:])
        assert match is not None
        return match.group(1)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/pending-board?asof={ASOF}")
        for needle in (
            "Pending-import board",
            "kinds: 2",
            "uploads: 3",
            "held: 2",
            "settled: 1",
            "held share: 66.67%",
            "uploaded after as-of: 1",
            "roster",
            "hours",
            "100.00%",
            "0.00%",
            "=Roster3677 &lt;x&gt;.csv",
            "2027-04-01",
            "waiting 9 days",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/pending-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Roster3677", text)
        roster = next(r for r in rows[1:] if r[1] == "roster")
        self.assertEqual(roster[2:5], ["2", "2", "0"])
        hours = next(r for r in rows[1:] if r[1] == "hours")
        self.assertEqual(hours[2:5], ["1", "0", "1"])
        self.today[0] = date(2027, 4, 10)
        self.post_ok(f"/import/confirm/{self.oldest_id}", {})
        moved = self.get_ok(f"/pending-board?asof={ASOF}")
        self.assertIn("held: 1", moved)
        self.assertIn("settled: 2", moved)
        self.assertIn("held share: 33.33%", moved)

    def test_no_asof_bad_asof_and_before_uploads(self) -> None:
        body = self.get_ok("/pending-board")
        self.assertIn("uploads: 4", body)
        self.assertIn("undefined", body)
        before = self.get_ok("/pending-board?asof=2027-03-31")
        self.assertIn("uploads: 0", before)
        self.assertIn("uploaded after as-of: 4", before)
        bad = self.get_ok("/pending-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("held share:", bad)
        refused = self.get_ok("/pending-board.csv")
        self.assertIn("asof is empty", refused)


if __name__ == "__main__":
    unittest.main()
