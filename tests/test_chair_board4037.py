"""Chair board: safety committee meetings per chair.

Hand calculation first (README, Safety committee meetings:
OSHA worker-participation guidance; no cadence, chair
quota, or share target is assumed), as of 2027-02-10:
- =Mona4037 <b>lead</b>: SC-A1-4037 site1 2027-01-10,
  present 2 absent 1, decision due 2027-01-20 converted
  and still open, so overdue; SC-B1-4037 site2 2027-02-01,
  present 1 absent 1, decision due 2027-02-20 never
  converted; SC-C1-4037 withdrawn; SC-A2-4037 2027-02-15
  after. Live 2, sites 2, listed 5, present 3, absent 2,
  attendance 60.00%, decisions 2, converted 1, never 1,
  closed 0, open 2, overdue 1, closed share 0.00%, latest
  SC-B1-4037 9 days before, oldest open decision due
  2027-01-20, 21 days past due.
- Karim4037: SC-A3-4037 site1 2027-02-08, present 2
  absent 0, decision due 2027-02-10 never converted (due
  today, not overdue). Live 1, attendance 100.00%,
  decisions 1, open 1, overdue 0, latest 2 days before.
- Sara4037: SC-B2-4037 2027-02-20 only, after. Live 0,
  attendance undefined, closed share undefined, no live
  meeting by then.
Totals: chairs 3, live meetings 3, sites 2, listed 7,
present 5, absent 2, attendance 71.43%, decisions 3,
converted 1, never converted 2, closed 0, open 3,
overdue 1, closed share 0.00%, withdrawn 1, after 2.
CSV header + 3 rows, asof in every row, formula chair
escaped. Recording SC-B3-4037 for Sara4037 on 2027-02-09
with 1 present and a decision due 2027-02-25 moves the
board: live 4, listed 8, present 6, attendance 75.00%,
decisions 4, open 4.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
MONA = "=Mona4037 <b>lead</b>"


class ChairBoard4037Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A4037", "Site B4037"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Chair Co4037",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        a1 = self.meeting("SC-A1-4037", 1, "2027-01-10", MONA)
        self.attendee(a1, "P1-4037", "present")
        self.attendee(a1, "P2-4037", "present")
        self.attendee(a1, "P3-4037", "absent")
        d1 = self.decision(a1, "Fix guard4037", "Owner1-4037", "2027-01-20")
        self.post_ok(
            f"/committee/{a1}",
            {
                "form": "convert",
                "decision_id": str(d1),
                "title": "Fix guard4037",
                "owner": "Owner1-4037",
                "due_date": "2027-01-20",
            },
        )
        b1 = self.meeting("SC-B1-4037", 2, "2027-02-01", MONA)
        self.attendee(b1, "P1-4037", "present")
        self.attendee(b1, "P4-4037", "absent")
        self.decision(b1, "Paint walkway4037", "Owner2-4037", "2027-02-20")
        c1 = self.meeting("SC-C1-4037", 1, "2027-01-05", MONA)
        self.post_ok(
            f"/committee/{c1}",
            {
                "form": "withdraw",
                "reason": "wrong date4037",
                "actor": "Lead4037",
                "event_date": "2027-01-06",
            },
        )
        self.meeting("SC-A2-4037", 1, "2027-02-15", MONA)
        a3 = self.meeting("SC-A3-4037", 1, "2027-02-08", "Karim4037")
        self.attendee(a3, "P5-4037", "present")
        self.attendee(a3, "P6-4037", "present")
        self.decision(a3, "Check ladder4037", "Owner3-4037", "2027-02-10")
        self.meeting("SC-B2-4037", 2, "2027-02-20", "Sara4037")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def meeting(self, meeting_id: str, site_id: int, day: str, chair: str) -> int:
        self.post_ok(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": str(site_id),
                "meeting_date": day,
                "chair": chair,
                "cadence_days": "30",
                "notes": "board4037",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM committee_meetings")[0][0])

    def attendee(self, meeting_pk: int, name: str, present: str) -> None:
        self.post_ok(
            f"/committee/{meeting_pk}",
            {"form": "attendee", "name": name, "role": "member", "present": present},
        )

    def decision(self, meeting_pk: int, text: str, owner: str, due: str) -> int:
        self.post_ok(
            f"/committee/{meeting_pk}",
            {"form": "decision", "decision": text, "owner": owner, "due_date": due},
        )
        return int(self.sql("SELECT MAX(id) FROM committee_decisions")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/chair-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Chair board",
            "chairs: 3",
            "live meetings: 3",
            "sites: 2",
            "listed: 7",
            "present: 5",
            "absent: 2",
            "attendance: 71.43%",
            "decisions: 3",
            "converted: 1",
            "never converted: 2",
            "closed: 0",
            "open: 3",
            "overdue: 1",
            "closed share: 0.00%",
            "withdrawn: 1",
            "after as-of: 2",
            "60.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "SC-B1-4037",
            "9 days",
            "21 days past due",
            "SC-A3-4037",
            "no live meeting by then",
            "/chair-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/chair-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona4037", text)
        b3 = self.meeting("SC-B3-4037", 2, "2027-02-09", "Sara4037")
        self.attendee(b3, "P7-4037", "present")
        self.decision(b3, "Label store4037", "Owner4-4037", "2027-02-25")
        moved = self.board()
        self.assertIn("live meetings: 4", moved)
        self.assertIn("listed: 8", moved)
        self.assertIn("present: 6", moved)
        self.assertIn("attendance: 75.00%", moved)
        self.assertIn("decisions: 4", moved)
        self.assertIn("open: 4", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("attendance: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live meetings:", bad)
        _status, _h, text = self.c.request("GET", "/chair-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
