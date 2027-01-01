"""Owner board: a respelled owner is one row, counts stand.

Hand calculation first (today 2027-01-11, board as of
2027-01-11, actions created 2027-01-11 on the screens, one site):
- "Refit guard72000" owner "Mona 72000" due 2027-01-09: open,
  overdue 2 days.
- "Order gloves72000" owner "mona  72000" (lowercase, double
  space -- the same owner respelled) due 2027-01-20: open
  upcoming.
- "Tag ladder72000" owner Omar72000 due 2027-01-20: open
  upcoming.
Board: owners 2 (not 3), counted 3, open 3, overdue 1, due
today 0, upcoming 2, closed 0, closed share 0.00%, withdrawn 0.
Mona's row: 2 counted, 2 open, 1 overdue, 1 upcoming, oldest
overdue Refit guard72000, 2 days overdue, next due 2027-01-09.
CSV header + 2 rows, owner "Mona 72000" once, counted sums to 3.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-01-11"


class OwnerBoardRespelledWd72000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Site72000", **SITE})
        self.action("Mona 72000", "Refit guard72000", "2027-01-09")
        self.action("mona  72000", "Order gloves72000", "2027-01-20")
        self.action("Omar72000", "Tag ladder72000", "2027-01-20")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def action(self, owner: str, title: str, due: str) -> None:
        self.post_ok(
            "/actions/new",
            {"title": title, "site_id": "1", "owner": owner, "due_date": due},
        )

    def test_respelled_owner_is_one_row(self) -> None:
        status, _h, body = self.c.request("GET", f"/owner-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        for needle in (
            "owners: 2",
            "counted actions: 3",
            "open: 3",
            "overdue: 1",
            "due today: 0",
            "upcoming: 2",
            "closed: 0",
            "closed share: 0.00%",
            "withdrawn: 0",
            "Mona 72000",
            "2 counted · 2 open · 1 overdue · 0 due today · 1 upcoming",
            "Refit guard72000 due 2027-01-09, 2 days overdue",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  72000", body)
        status, _h, text = self.c.request("GET", f"/owner-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 72000"), 1)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        mona = next(r for r in rows[1:] if r[1] == "Mona 72000")
        self.assertEqual(mona[2:7], ["2", "2", "1", "0", "1"])
        self.assertEqual(mona[15], "2027-01-09")


if __name__ == "__main__":
    unittest.main()
