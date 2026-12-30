"""Attendance board: toolbox attendance per worker at a date.

Hand calculation first (README, Toolbox talks: instruction duty
1926.21(b)(2), no frequency or attendance quota prescribed, so
none is assumed), as of 2027-02-10. Workers W1/W2 at Site
A3774, W3/W4 at Site B3774, W5 at Site C3774, hired 2026-11-02:
- Ladders3774 at A 2027-01-20, W1 present, W2 absent.
- Heat3774 at B 2027-02-01, W3 present, W4 absent.
- Falls3774 at A 2027-02-05 withdrawn (apart), W1 present.
- Tools3774 at B 2027-02-08, W4 present, W3 absent.
- Sling3774 at A 2027-02-15, after the date (apart), W2 present.
- Dust3774 at B 2027-02-20, after the date (apart), W3 present.
- Crane3774 at C 2027-02-20, after the date (apart), W5 present.
Per worker: W1 expected 1, present 1, absent 0, share 100.00%,
withdrawn 1, after 1, latest live Ladders3774 present 21 days
before. W2 expected 1, present 0, absent 1, share 0.00%,
withdrawn 1, after 1, latest absent. W3 expected 2, present 1,
absent 1, share 50.00%, after 1, latest Tools3774 absent 2 days
before. W4 expected 2, present 1, absent 1, share 50.00%,
latest Tools3774 present. W5 expected 0, share undefined, no
live talk expected by then, after 1.
Totals: workers 5, expected 6, present 3, absent 3, attendance
share 50.00%, withdrawn 2, after as-of 5. CSV header + 5 rows,
asof in every row, formula name escaped. Recording a talk at B
2027-02-10 with W3 present on the toolbox screen moves the
board: expected 8, present 4, share 50.00%, W3 66.67%,
W4 33.33%.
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
ANA = "=Ana3774 <b>Lead</b>"


class AttendanceBoard3774Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3774", "Site B3774", "Site C3774"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Attendance Co3774",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            f"W1-3774,{ANA},Fitter,Site A3774,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W2-3774,Ben3774,Fitter,Site A3774,2026-11-02,"
            "2001-07-08,M,employee,yes\n"
            "W3-3774,Cid3774,Fitter,Site B3774,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W4-3774,Dee3774,Fitter,Site B3774,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W5-3774,Eve3774,Fitter,Site C3774,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.talk(1, "2027-01-20", "Ladders3774", attendee_1="1")
        self.talk(2, "2027-02-01", "Heat3774", attendee_3="1")
        falls = self.talk(1, "2027-02-05", "Falls3774", attendee_1="1")
        self.post_ok(f"/toolbox/{falls}/withdraw", {"reason": "wrong sheet3774"})
        self.talk(2, "2027-02-08", "Tools3774", attendee_4="1")
        self.talk(1, "2027-02-15", "Sling3774", attendee_2="1")
        self.talk(2, "2027-02-20", "Dust3774", attendee_3="1")
        self.talk(3, "2027-02-20", "Crane3774", attendee_5="1")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def talk(self, site_id, when, topic, **attendees) -> int:
        headers = self.post_ok(
            "/toolbox",
            {
                "site_id": str(site_id),
                "talk_date": when,
                "topic": topic,
                "presenter": "Lead3774",
                "notes": "",
                **attendees,
            },
        )
        location = dict(headers).get("Location", "")
        return int(location.rstrip("/").rsplit("/", 1)[-1])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/attendance-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Attendance board",
            "workers: 5",
            "expected: 6",
            "present: 3",
            "absent: 3",
            "withdrawn: 2",
            "after as-of: 5",
            "attendance share: 50.00%",
            "100.00%",
            "0.00%",
            "undefined",
            "&lt;b&gt;Lead&lt;/b&gt;",
            "Ladders3774",
            "21 days",
            "no live talk expected by then",
            "/attendance-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/attendance-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Ana3774", text)
        self.talk(2, "2027-02-10", "Scaffold3774", attendee_3="1")
        moved = self.board()
        self.assertIn("expected: 8", moved)
        self.assertIn("present: 4", moved)
        self.assertIn("66.67%", moved)
        self.assertIn("33.33%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("attendance share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("expected:", bad)
        _status, _h, text = self.c.request("GET", "/attendance-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
