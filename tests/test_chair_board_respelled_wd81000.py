"""Chair board counts a respelled chair once (wd81000).

Hand calculation first (today 2027-01-11, board as of
2027-01-11, one site):
- SC-81000 2027-01-04 chair "Mona 81000": present 2 absent 1,
  decision due 2027-01-09 never converted, open, overdue.
- SC-81001 2027-01-08 chair "mona  81000" (lowercase, double
  space, the same chair respelled): present 1 absent 0,
  decision due 2027-01-20 open, not overdue.
- SC-81002 2027-01-10 chair Omar81000: present 1, decision
  due 2027-01-20 open.
Board: chairs 2, live meetings 3, sites 1, listed 5,
present 4, absent 1, attendance 80.00%, decisions 3,
converted 0, never converted 3, closed 0, open 3, overdue 1,
closed share 0.00%, withdrawn 0, after as-of 0. Mona's row:
2 live, listed 4, present 3, absent 1, attendance 75.00%,
decisions 2, open 2, overdue 1, latest SC-81001 3 days
before, oldest open 2 days past due. CSV header + 2 rows,
chair "Mona 81000" once, live sums to 3.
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


class ChairBoardRespelledWd81000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Site81000", **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Chair Co81000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        a = self.meeting("SC-81000", "2027-01-04", "Mona 81000")
        self.attendee(a, "P1-81000", "present")
        self.attendee(a, "P2-81000", "present")
        self.attendee(a, "P3-81000", "absent")
        self.decision(a, "Fix guard81000", "2027-01-09")
        b = self.meeting("SC-81001", "2027-01-08", "mona  81000")
        self.attendee(b, "P1-81000", "present")
        self.decision(b, "Paint walkway81000", "2027-01-20")
        c = self.meeting("SC-81002", "2027-01-10", "Omar81000")
        self.attendee(c, "P4-81000", "present")
        self.decision(c, "Check ladder81000", "2027-01-20")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def meeting(self, meeting_id: str, day: str, chair: str) -> int:
        self.post_ok(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": "1",
                "meeting_date": day,
                "chair": chair,
                "cadence_days": "30",
                "notes": "board81000",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM committee_meetings")[0][0])

    def attendee(self, meeting_pk: int, name: str, present: str) -> None:
        self.post_ok(
            f"/committee/{meeting_pk}",
            {"form": "attendee", "name": name, "role": "member", "present": present},
        )

    def decision(self, meeting_pk: int, text: str, due: str) -> None:
        self.post_ok(
            f"/committee/{meeting_pk}",
            {
                "form": "decision",
                "decision": text,
                "owner": "Owner81000",
                "due_date": due,
            },
        )

    def test_respelled_chair_one_row(self) -> None:
        status, _h, body = self.c.request("GET", "/chair-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        for needle in (
            "chairs: 2",
            "live meetings: 3",
            "sites: 1",
            "listed: 5",
            "present: 4",
            "absent: 1",
            "attendance: 80.00%",
            "decisions: 3",
            "never converted: 3",
            "open: 3",
            "overdue: 1",
            "closed share: 0.00%",
            "withdrawn: 0",
            "after as-of: 0",
            "2 live · 1 sites touched · 4 listed · 3 present · 1 absent",
            "75.00%",
            "SC-81001 on 2027-01-08, 3 days before",
            "2 days past due",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 81000"), 1)
        self.assertNotIn("mona  81000", body)
        status, _h, text = self.c.request("GET", "/chair-board.csv?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 81000"), 1)
        mona = next(r for r in rows[1:] if r[1] == "Mona 81000")
        self.assertEqual(
            mona[2:15],
            ["2", "1", "4", "3", "1", "75.00%", "2", "0", "2", "0", "2", "1", "0.00%"],
        )


if __name__ == "__main__":
    unittest.main()
