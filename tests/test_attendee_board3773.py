"""Attendee board: committee attendance per attendee at a date.

Hand calculation first (README, Safety committee meetings:
OSHA worker-participation guidance; no cadence or attendance
quota is assumed, presence chosen per attendee), as of
2027-02-10. Live meetings M1 2027-01-20 site A, M2 2027-02-01
site B, M3 2027-02-08 site A; M4 2027-02-15 after the date;
M5 2027-01-25 withdrawn.
- "=Mona3773 <x>": present M1, absent M2, present M3. Listed 3,
  present 2, absent 1, attendance 66.67%, sites 2, latest
  meeting M3 on 2027-02-08, 2 days before.
- "Omar3773": absent M1, absent M2. Listed 2, present 0,
  absent 2, attendance 0.00%, sites 2.
- "Sara3773": present only at M4 after the date, apart.
  Listed 0, attendance undefined.
- "Gone3773": present only at withdrawn M5, apart. Listed 0,
  attendance undefined.
Totals: attendees 4, listed 5, present 2, absent 3, attendance
40.00%, withdrawn-meeting attendees 1, after as-of 1. CSV
header + 4 rows, asof in every row, formula name escaped.
Adding Omar3773 present at M3 on the committee screen moves
the board: listed 6, present 3, absent 3, attendance 50.00%;
Omar3773 listed 3, present 1, absent 2, 33.33%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class AttendeeBoard3773Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3773", "Site B3773"):
            self.post_ok("/sites", {"name": name, **SITE})
        m1 = self.meeting("M1-3773", "1", "2027-01-20")
        m2 = self.meeting("M2-3773", "2", "2027-02-01")
        self.m3 = self.meeting("M3-3773", "1", "2027-02-08")
        m4 = self.meeting("M4-3773", "1", "2027-02-15")
        m5 = self.meeting("M5-3773", "1", "2027-01-25")
        self.attend(m1, "=Mona3773 <x>", "present")
        self.attend(m2, "=Mona3773 <x>", "absent")
        self.attend(m3 := self.m3, "=Mona3773 <x>", "present")
        self.attend(m1, "Omar3773", "absent")
        self.attend(m2, "Omar3773", "absent")
        self.attend(m4, "Sara3773", "present")
        self.attend(m5, "Gone3773", "present")
        self.post_ok(
            f"/committee/{m5}",
            {
                "form": "withdraw",
                "reason": "Wrong3773",
                "actor": "Lead3773",
                "event_date": "2027-01-26",
            },
        )
        del m3

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def meeting(self, meeting_id: str, site_id: str, day: str) -> int:
        self.post_ok(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": site_id,
                "meeting_date": day,
                "chair": "Chair3773",
                "cadence_days": "30",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM committee_meetings").fetchone()
        conn.close()
        return int(row[0])

    def attend(self, meeting_pk: int, name: str, present: str) -> None:
        self.post_ok(
            f"/committee/{meeting_pk}",
            {"form": "attendee", "name": name, "role": "member", "present": present},
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/attendee-board?asof={ASOF}")
        for needle in (
            "Attendee board",
            "attendees: 4",
            "listed: 5",
            "present: 2",
            "absent: 3",
            "attendance: 40.00%",
            "withdrawn-meeting attendees: 1",
            "after as-of: 1",
            "=Mona3773 &lt;x&gt;",
            "3 listed · 2 present · 1 absent · 2 sites",
            "66.67%",
            "M3-3773",
            "2 days",
            "Omar3773",
            "2 listed · 0 present · 2 absent · 2 sites",
            "0.00%",
            "Sara3773",
            "Gone3773",
            "undefined",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<x>", body.replace("&lt;x&gt;", ""))

        csv_body = self.get_ok(f"/attendee-board.csv?asof={ASOF}")
        rows = list(csv.reader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_name = {r[1]: r for r in rows[1:]}
        self.assertIn("'=Mona3773 <x>", by_name)
        self.assertEqual(by_name["'=Mona3773 <x>"][2:6], ["3", "2", "1", "66.67%"])
        self.assertEqual(by_name["Omar3773"][2:6], ["2", "0", "2", "0.00%"])
        self.assertEqual(by_name["Sara3773"][5], "undefined")

        # Recording Omar present at M3 moves the board.
        self.attend(self.m3, "Omar3773", "present")
        body = self.get_ok(f"/attendee-board?asof={ASOF}")
        for needle in (
            "listed: 6",
            "present: 3",
            "absent: 3",
            "attendance: 50.00%",
            "3 listed · 1 present · 2 absent · 2 sites",
            "33.33%",
        ):
            self.assertIn(needle, body)

    def test_no_asof_and_bad_date(self) -> None:
        body = self.get_ok("/attendee-board")
        self.assertIn("Attendee board", body)
        self.assertIn("attendance: undefined", body)
        body = self.get_ok("/attendee-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/attendee-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("attendees: 4", body)


if __name__ == "__main__":
    unittest.main()
