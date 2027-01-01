"""Reporter board: hazard reports per reporter at a date.

Hand calculation first (README, Near misses and hazard reports:
OSHA 3886 simple reporting procedure with an anonymous option;
a blank reporter is not named and is never merged into a person,
and no deadline, frequency or reporter quota is prescribed, so
none is assumed), as of 2027-02-10:
- =Mona3778 <b>Lead</b>: NM-3778 near miss at A 2027-01-20,
  converted; HZ-3778 hazard at B 2027-02-01, open; HZ2-3778
  hazard at A 2027-02-05 withdrawn (apart); NM2-3778 near miss
  at A 2027-02-15, after the date (apart). Live 2 (near miss 1,
  hazard 1), converted 1, open 1, converted share 50.00%,
  sites 2, oldest open HZ-3778, 9 days old.
- Omar3778: HZ3-3778 hazard at A 2027-02-08, open. Live 1,
  converted share 0.00%, oldest open 2 days old.
- not named (blank reporter): NM3-3778 near miss at B
  2027-01-25, converted. Live 1, converted share 100.00%.
- Sara3778: HZ4-3778 hazard at B 2027-02-20 only, after the
  date. Live 0, share undefined, no live report by then.
Totals: reporters 4, live reports 4, near misses 2, hazards 2,
converted 2, open 2, converted share 50.00%, withdrawn 1,
after as-of 2. CSV header + 4 rows, asof in every row, formula
reporter escaped. Converting Omar3778's HZ3-3778 on the hazard
screen moves the board: converted 3, open 1, share 75.00%.
Each conversion carries its own title: converting into an
identical open action is refused.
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
MONA = "=Mona3778 <b>Lead</b>"


class ReporterBoard3778Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 20)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A3778", "Site B3778"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Reporter Co3778",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        # Conversions are recorded on their own days, before the
        # as-of date, so they count on the board read at as-of.
        nm = self.report("NM-3778", "near_miss", 1, "2027-01-20", MONA)
        self.today = date(2027, 1, 21)
        self.convert(nm)
        self.today = date(2027, 1, 25)
        anon = self.report("NM3-3778", "near_miss", 2, "2027-01-25", "")
        self.today = date(2027, 1, 26)
        self.convert(anon)
        self.today = date(2027, 2, 1)
        self.report("HZ-3778", "hazard", 2, "2027-02-01", MONA)
        self.today = date(2027, 2, 5)
        gone = self.report("HZ2-3778", "hazard", 1, "2027-02-05", MONA)
        self.post_ok(f"/hazards/{gone}/withdraw", {"reason": "duplicate3778"})
        self.today = date(2027, 2, 8)
        self.omar = self.report("HZ3-3778", "hazard", 1, "2027-02-08", "Omar3778")
        self.today = date(2027, 2, 15)
        self.report("NM2-3778", "near_miss", 1, "2027-02-15", MONA)
        self.today = date(2027, 2, 20)
        self.report("HZ4-3778", "hazard", 2, "2027-02-20", "Sara3778")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith("303"), (path, status, body[-300:]))
        return headers

    def report(self, report_id, kind, site_id, when, reporter) -> int:
        headers = self.post_ok(
            "/hazards",
            {
                "report_id": report_id,
                "kind": kind,
                "site_id": str(site_id),
                "reported_date": when,
                "reporter": reporter,
                "location": "Bay3778",
                "description": "Seen3778",
                "immediate_action": "Stopped3778",
            },
        )
        location = dict(headers).get("Location", "")
        return int(location.rstrip("/").rsplit("/", 1)[-1])

    def convert(self, report_pk: int) -> None:
        # Each conversion is its own work: an identical open
        # action (same title, site, owner, due date) is refused.
        self.post_ok(
            f"/hazards/{report_pk}/convert",
            {
                "title": f"Fix3778-{report_pk}",
                "owner": "Nadia3778",
                "due_date": "2027-02-20",
            },
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/reporter-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Reporter board",
            "reporters: 4",
            "live reports: 4",
            "near misses: 2",
            "hazards: 2",
            "converted: 2",
            "open: 2",
            "withdrawn: 1",
            "after as-of: 2",
            "converted share: 50.00%",
            "100.00%",
            "0.00%",
            "undefined",
            "not named",
            "&lt;b&gt;Lead&lt;/b&gt;",
            "HZ-3778",
            "9 days",
            "no live report by then",
            "/reporter-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/reporter-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3778", text)
        self.today = date(2027, 2, 10)
        self.convert(self.omar)
        moved = self.board()
        self.assertIn("converted: 3", moved)
        self.assertIn("open: 1", moved)
        self.assertIn("converted share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("converted share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live reports:", bad)
        _status, _h, text = self.c.request("GET", "/reporter-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
