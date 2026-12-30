"""Returner board: returned inspection rounds per returner.

Hand calculation first (README, Inspection plan: 29 CFR
1926.20(b)(2) frequent and regular inspections by designated
competent persons; no return/rework deadline or returner
quota is assumed), as of 2027-02-10:
- =Mona3978 <b>lead</b>: round A site A North3978 returned
  2027-01-22, still returned; round B site B Yard3978
  returned 2027-02-01 then resubmitted, superseded; round H
  returned 2027-01-25 then withdrawn. Live 2, still returned
  1, superseded 1, withdrawn 1, still-returned share 50.00%,
  sites 2, areas 2, submitters 2, latest Yard3978
  2027-02-01, 9 days before, oldest still returned North3978
  waiting 19 days.
- Karim3978: rounds D and E returned 2027-02-08 and
  2027-02-09, both still returned. Live 2, still 2, share
  100.00%, latest 2027-02-09, 1 day before, oldest waiting
  2 days.
- Sara3978: round F returned 2027-02-20 only, after.
  Live 0, share undefined, no live return by then.
Totals: returners 3, live returns 4, still returned 3,
superseded 1, withdrawn 1, after as-of 1, still-returned
share 75.00%. CSV header + 3 rows, asof in every row,
formula returner escaped. Resubmitting round D on the screen
moves the board: still returned 2, superseded 2, share
50.00%.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
MONA = "=Mona3978 <b>lead</b>"


class ReturnerBoard3978Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 20)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A3978", "Site B3978"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Returner Co3978",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.rounds: dict[str, int] = {}
        self.returned("A", 1, "North3978", "Omar3978", MONA, date(2027, 1, 22))
        self.returned("H", 1, "Gate3978", "Omar3978", MONA, date(2027, 1, 25))
        self.post_ok(
            f"/inspections/{self.rounds['H']}/withdraw",
            {"reason": "duplicate3978"},
        )
        self.returned("B", 2, "Yard3978", "Sara3978", MONA, date(2027, 2, 1))
        self.today = date(2027, 2, 3)
        self.post_ok(
            f"/inspections/{self.rounds['B']}/resubmit",
            {"submitted_by": "Sara3978"},
        )
        self.returned("D", 1, "Gate3978", "Omar3978", "Karim3978", date(2027, 2, 8))
        self.returned("E", 1, "Store3978", "Omar3978", "Karim3978", date(2027, 2, 9))
        self.returned("F", 2, "Yard3978", "Omar3978", "Sara3978", date(2027, 2, 20))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def returned(
        self,
        key: str,
        site_id: int,
        area: str,
        submitter: str,
        returner: str,
        day: date,
    ) -> None:
        self.today = day
        headers = self.post_ok(
            "/inspections",
            {
                "site_id": str(site_id),
                "inspection_date": day.isoformat(),
                "inspector": "Inspector3978",
                "area": area,
                "status": "done",
                "notes": "",
            },
        )
        pk = int(headers["Location"].rsplit("/", 1)[1])
        self.rounds[key] = pk
        self.post_ok(f"/inspections/{pk}/submit", {"submitted_by": submitter})
        self.post_ok(
            f"/inspections/{pk}/return",
            {"reason": "photos missing3978", "returned_by": returner},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/returner-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Returner board",
            "returners: 3",
            "live returns: 4",
            "still returned: 3",
            "superseded: 1",
            "withdrawn: 1",
            "after as-of: 1",
            "still-returned share: 75.00%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "Yard3978",
            "9 days",
            "waiting 19 days",
            "no live return by then",
            "/returner-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/returner-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3978", text)
        self.today = date(2027, 2, 10)
        self.post_ok(
            f"/inspections/{self.rounds['D']}/resubmit",
            {"submitted_by": "Omar3978"},
        )
        moved = self.board()
        self.assertIn("still returned: 2", moved)
        self.assertIn("superseded: 2", moved)
        self.assertIn("still-returned share: 50.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("still-returned share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live returns:", bad)
        _status, _h, text = self.c.request("GET", "/returner-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
