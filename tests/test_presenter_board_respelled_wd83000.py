"""Presenter board: a respelled presenter is one presenter.

Hand calculation first, as of 2027-02-10. Workers W1/W2 at
Site A83000, W3 at Site B83000, hired 2026-11-02:
- Mona 83000: Ladders83000 at A 2027-01-20, 1 present of 2
  expected; the same presenter respelled "mona  83000":
  Heat83000 at B 2027-02-01, 1 present of 1. One row, first
  spelling stands: live 2, present 2, expected 3, share
  66.67%, sites 2, latest Heat83000 2027-02-01, 9 days before.
- Omar83000: Tools83000 at A 2027-02-08, 0 present of 2.
  Live 1, share 0.00%.
Totals: presenters 2, live talks 3, present 2, expected 5,
attendance share 40.00%. CSV header + 2 rows, Mona once,
live talks sum to 3.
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


class PresenterBoardRespelledWd83000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A83000", "Site B83000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Presenter Co83000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "W1-83000,Ana83000,Fitter,Site A83000,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
            "W2-83000,Ben83000,Fitter,Site A83000,2026-11-02,"
            "2001-07-08,M,employee,yes\n"
            "W3-83000,Cid83000,Fitter,Site B83000,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.talk(1, "2027-01-20", "Ladders83000", "Mona 83000", attendee_1="1")
        self.talk(2, "2027-02-01", "Heat83000", "mona  83000", attendee_3="1")
        self.talk(1, "2027-02-08", "Tools83000", "Omar83000")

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

    def test_respelled_presenter_counts_once(self) -> None:
        status, _h, body = self.c.request("GET", f"/presenter-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        for needle in (
            "presenters: 2",
            "live talks: 3",
            "present: 2",
            "expected: 5",
            "attendance share: 40.00%",
            "Mona 83000",
            "2 live",
            "66.67%",
            "2 sites",
            "Heat83000 on 2027-02-01, 9 days before",
            "0.00%",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  83000", body)
        status, _h, text = self.c.request("GET", f"/presenter-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 83000"), 1)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)


if __name__ == "__main__":
    unittest.main()
