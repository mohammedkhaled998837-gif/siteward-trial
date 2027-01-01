"""Attendee board: a respelled attendee is one row, counts stand.

Hand calculation first, as of 2027-02-10:
- M1-84100 2027-01-20 site A: "Mona 84100" present, Omar84100
  absent. M2-84100 2027-02-01 site B: "mona  84100" absent,
  Omar84100 present. M3-84100 2027-02-08 site A: "MONA 84100"
  present.
- One row under the first spelling: Mona listed 3, present 2,
  absent 1, attendance 66.67%, sites 2, latest M3-84100 on
  2027-02-08, 2 days before. Omar listed 2, present 1, absent 1,
  50.00%, sites 2.
Totals: attendees 2, listed 5, present 3, absent 2, attendance
60.00%. CSV header + 2 rows, "Mona 84100" once, listed sums 5.
Adding Omar84100 absent at M3 from the committee screen moves
the board: listed 6, present 3, absent 3, attendance 50.00%;
Omar listed 3, present 1, absent 2, 33.33%; attendees still 2.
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


class AttendeeBoardRespelledWd84100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A84100", "Site B84100"):
            self.post_ok("/sites", {"name": name, **SITE})
        m1 = self.meeting("M1-84100", "1", "2027-01-20")
        m2 = self.meeting("M2-84100", "2", "2027-02-01")
        self.m3 = self.meeting("M3-84100", "1", "2027-02-08")
        self.attend(m1, "Mona 84100", "present")
        self.attend(m1, "Omar84100", "absent")
        self.attend(m2, "mona  84100", "absent")
        self.attend(m2, "Omar84100", "present")
        self.attend(self.m3, "MONA 84100", "present")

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
                "chair": "Chair84100",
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

    def test_respelled_attendee_one_row_counts_stand(self) -> None:
        body = self.get_ok(f"/attendee-board?asof={ASOF}")
        for needle in (
            "attendees: 2",
            "listed: 5",
            "present: 3",
            "absent: 2",
            "attendance: 60.00%",
            "Mona 84100",
            "3 listed · 2 present · 1 absent · 2 sites",
            "66.67%",
            "M3-84100",
            "2 days before",
            "Omar84100",
            "2 listed · 1 present · 1 absent · 2 sites",
            "50.00%",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  84100", body)
        self.assertNotIn("MONA 84100", body)

        csv_body = self.get_ok(f"/attendee-board.csv?asof={ASOF}")
        rows = list(csv.reader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 3)
        by_name = {r[1]: r for r in rows[1:]}
        self.assertEqual(by_name["Mona 84100"][2:7], ["3", "2", "1", "66.67%", "2"])
        self.assertEqual(by_name["Omar84100"][2:7], ["2", "1", "1", "50.00%", "2"])
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 5)

        self.attend(self.m3, "Omar84100", "absent")
        body = self.get_ok(f"/attendee-board?asof={ASOF}")
        for needle in (
            "attendees: 2",
            "listed: 6",
            "present: 3",
            "absent: 3",
            "attendance: 50.00%",
            "3 listed · 1 present · 2 absent · 2 sites",
            "33.33%",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
