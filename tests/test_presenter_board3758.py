"""Presenter board: toolbox talks per presenter at a date.

Hand calculation first (README, Toolbox talks: instruction duty
1926.21(b)(2), no frequency, duration, topic or presenter quota
prescribed, so none is assumed), as of 2027-02-10. Workers
W1/W2 at Site A3758, W3 at Site B3758, all hired 2026-11-02:
- =Mona3758 <b>Lead</b>: Ladders3758 at A 2027-01-20, W1 present
  of 2 expected; Heat3758 at B 2027-02-01, W3 present of 1;
  Falls3758 at A 2027-02-05 withdrawn (apart); Sling3758 at A
  2027-02-15, after the date (apart). Live 2, present 2,
  expected 3, attendance share 66.67%, sites 2, latest live
  Heat3758 2027-02-01, 9 days before.
- Omar3758: Tools3758 at A 2027-02-08, nobody present of 2.
  Live 1, share 0.00%, sites 1, latest 2 days before.
- Sara3758: Dust3758 at B 2027-02-20 only, after the date.
  Live 0, share undefined, no live talk by then.
Totals: presenters 3, live talks 3, withdrawn 1, after as-of 2,
present 2, expected 5, attendance share 40.00%. CSV header +
3 rows, asof in every row, formula presenter escaped. Recording
Omar3758 Dust3758 at B 2027-02-10 with W3 present on the
toolbox screen moves the board: live 4, present 3, expected 6,
share 50.00%.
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
MONA = "=Mona3758 <b>Lead</b>"


class PresenterBoard3758Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3758", "Site B3758"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Presenter Co3758",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "W1-3758,Ana3758,Fitter,Site A3758,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W2-3758,Ben3758,Fitter,Site A3758,2026-11-02,"
            "2001-07-08,M,employee,yes\n"
            "W3-3758,Cid3758,Fitter,Site B3758,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.talk(1, "2027-01-20", "Ladders3758", MONA, attendee_1="1")
        self.talk(2, "2027-02-01", "Heat3758", MONA, attendee_3="1")
        falls = self.talk(1, "2027-02-05", "Falls3758", MONA, attendee_1="1")
        self.post_ok(f"/toolbox/{falls}/withdraw", {"reason": "wrong sheet3758"})
        self.talk(1, "2027-02-15", "Sling3758", MONA, attendee_1="1")
        self.talk(1, "2027-02-08", "Tools3758", "Omar3758")
        self.talk(2, "2027-02-20", "Dust3758", "Sara3758", attendee_3="1")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def talk(self, site_id, when, topic, presenter, **attendees) -> int:
        headers = self.post_ok(
            "/toolbox",
            {
                "site_id": str(site_id),
                "talk_date": when,
                "topic": topic,
                "presenter": presenter,
                "notes": "",
                **attendees,
            },
        )
        location = dict(headers).get("Location", "")
        return int(location.rstrip("/").rsplit("/", 1)[-1])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/presenter-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Presenter board",
            "presenters: 3",
            "live talks: 3",
            "withdrawn: 1",
            "after as-of: 2",
            "present: 2",
            "expected: 5",
            "attendance share: 40.00%",
            "66.67%",
            "0.00%",
            "undefined",
            "&lt;b&gt;Lead&lt;/b&gt;",
            "Heat3758",
            "9 days",
            "no live talk by then",
            "/presenter-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/presenter-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3758", text)
        self.talk(2, "2027-02-10", "Dust3758", "Omar3758", attendee_3="1")
        moved = self.board()
        self.assertIn("live talks: 4", moved)
        self.assertIn("present: 3", moved)
        self.assertIn("expected: 6", moved)
        self.assertIn("attendance share: 50.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("attendance share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live talks:", bad)
        _status, _h, text = self.c.request("GET", "/presenter-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
