"""Topic board counts a respelled topic once (wd165000).

Hand calculation first, as of 2027-02-10. Workers W1/W2 at
Site A165000, W3 at Site B165000, hired 2026-11-02:
- "Guarding 165000" at A 2027-01-20, presenter "Mona 165000",
  W1 present of 2 expected.
- Same topic respelled "guarding  165000" at B 2027-02-01,
  presenter "mona  165000", W3 present of 1 expected.
- "Heat165000" at A 2027-02-08, Omar165000, nobody present
  of 2 expected.
Topics 2 not 3, live talks 3, present 2, expected 5,
attendance share 40.00%. Guarding row live 2, present 2,
expected 3, share 66.67%, sites 2, presenters 1, latest
2027-02-01, 9 days before. Heat row live 1, share 0.00%.
CSV header + 2 rows, live sum 3, "Guarding 165000" once.
Recording "GUARDING 165000" at B 2027-02-09 by
"MONA 165000" with W3 present moves the board: topics
still 2, live 4, present 3, expected 6, share 50.00%.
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


class TopicBoardRespelledWd165000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A165000", "Site B165000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Topic Co165000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "W1-165000,Ana165000,Fitter,Site A165000,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W2-165000,Ben165000,Fitter,Site A165000,2026-11-02,"
            "2001-07-08,M,employee,yes\n"
            "W3-165000,Cid165000,Fitter,Site B165000,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.talk(1, "2027-01-20", "Guarding 165000", "Mona 165000", attendee_1="1")
        self.talk(2, "2027-02-01", "guarding  165000", "mona  165000", attendee_3="1")
        self.talk(1, "2027-02-08", "Heat165000", "Omar165000")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def talk(self, site_id, when, topic, presenter, **attendees) -> None:
        self.post_ok(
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

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/topic-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_topic_is_one_row(self) -> None:
        body = self.board()
        for needle in (
            "topics: 2",
            "live talks: 3",
            "present: 2",
            "expected: 5",
            "attendance share: 40.00%",
            (
                "2 live · 0 withdrawn · 0 after as-of · 2 present · "
                "3 expected · 2 sites · 1 presenters"
            ),
            "66.67%",
            "0.00%",
            "9 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Guarding 165000"), 1)
        status, _h, text = self.c.request("GET", f"/topic-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Guarding 165000"), 1)
        self.talk(2, "2027-02-09", "GUARDING 165000", "MONA 165000", attendee_3="1")
        moved = self.board()
        for needle in (
            "topics: 2",
            "live talks: 4",
            "present: 3",
            "expected: 6",
            "attendance share: 50.00%",
            "75.00%",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
