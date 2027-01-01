"""Committee decisions board: a respelled owner is one owner.

Hand calculation first (today 2027-01-11, board as of
2027-01-11): meeting SC-71000 on 2027-01-08. "Refit
guard71000" owner "Mona 71000" due 2027-01-09, never
converted, open and 2 days past due. "Order gloves71000"
owner "mona  71000" (the same owner respelled) due
2027-01-20, open. "Tag ladder71000" owner Omar71000 due
2027-01-20, open. Owners 2, decisions 3, never converted 3,
closed 0, open 3, overdue 1, closed share 0.00%; Mona's row
2 decisions, 2 open, 1 overdue, oldest Refit guard71000.
CSV header + 2 rows, "Mona 71000" once.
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


class DecisionsBoardRespelledWd71000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Site71000", **SITE})
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-71000",
                "site_id": "1",
                "meeting_date": "2027-01-08",
                "chair": "Dana71000",
                "cadence_days": "30",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        meeting = int(
            conn.execute("SELECT MAX(id) FROM committee_meetings").fetchone()[0]
        )
        conn.close()
        for text, owner, due in (
            ("Refit guard71000", "Mona 71000", "2027-01-09"),
            ("Order gloves71000", "mona  71000", "2027-01-20"),
            ("Tag ladder71000", "Omar71000", "2027-01-20"),
        ):
            self.post_ok(
                f"/committee/{meeting}",
                {"form": "decision", "decision": text, "owner": owner, "due_date": due},
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def test_respelled_owner_is_one_row(self) -> None:
        status, _h, body = self.c.request(
            "GET", "/committee-decisions-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        for needle in (
            "owners: 2",
            "decisions: 3",
            "never converted: 3",
            "closed: 0",
            "open: 3",
            "overdue: 1",
            "closed share: 0.00%",
            "2 decisions",
            "Refit guard71000, 2 days past due",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 71000"), 1)
        self.assertNotIn("mona  71000", body)
        status, _h, text = self.c.request(
            "GET", "/committee-decisions-board.csv?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 71000"), 1)


if __name__ == "__main__":
    unittest.main()
