"""Open hazard/near-miss reports from earlier days stay named on Today.

Hand first, today 2027-01-11:
- HZ-2416 hazard reported 2027-01-08, unconverted: open 3 days.
- NM-2416 near miss reported 2027-01-09, unconverted: open 2 days.
- Reported today, withdrawn, and converted reports are absent
  from the card. Converting HZ-2416 clears only it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class HazardMorningWd2416Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha Yard2416", **SITE})
        self.hz = self.report("HZ-2416", "hazard", "2027-01-08", "Unguarded edge2416")
        self.report("NM-2416", "near_miss", "2027-01-09", "Load swung2416")
        self.report("HZ-TODAY2416", "hazard", "2027-01-11", "Fresh2416")
        gone = self.report("HZ-GONE2416", "hazard", "2027-01-08", "Gone2416")
        self.post_ok(f"/hazards/{gone}/withdraw", {"reason": "Duplicate2416"})
        done = self.report("HZ-DONE2416", "hazard", "2027-01-08", "Done2416")
        self.post_ok(
            f"/hazards/{done}/convert",
            {
                "title": "Fix done2416",
                "owner": "Nadia2416",
                "due_date": "2027-01-20",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def report(self, code: str, kind: str, day: str, description: str) -> int:
        self.post_ok(
            "/hazards",
            {
                "report_id": code,
                "kind": kind,
                "site_id": "1",
                "reported_date": day,
                "reporter": "Sara2416",
                "location": "Deck edge2416",
                "description": description,
                "immediate_action": "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM hazard_reports")[0][0])

    def test_open_reports_named_on_today_until_converted(self) -> None:
        today = self.get_ok("/")
        self.assertIn("Open hazard and near-miss reports", today)
        self.assertIn("HZ-2416", today)
        self.assertIn("Unguarded edge2416", today)
        self.assertIn("Deck edge2416", today)
        self.assertIn("Alpha Yard2416", today)
        self.assertIn("2027-01-08", today)
        self.assertIn("open 3 days", today)
        self.assertIn("NM-2416", today)
        self.assertIn("Load swung2416", today)
        self.assertIn("open 2 days", today)
        self.assertNotIn("Fresh2416", today)
        self.assertNotIn("Gone2416", today)
        self.assertNotIn("Done2416", today)
        # Reopening the app keeps them named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today = self.get_ok("/")
        self.assertIn("HZ-2416", today)
        self.assertIn("NM-2416", today)
        # Converting the first clears only it.
        self.post_ok(
            f"/hazards/{self.hz}/convert",
            {
                "title": "Guard edge2416",
                "owner": "Nadia2416",
                "due_date": "2027-01-20",
            },
        )
        today = self.get_ok("/")
        self.assertNotIn("Unguarded edge2416", today)
        self.assertIn("NM-2416", today)
        self.assertIn("open 2 days", today)


if __name__ == "__main__":
    unittest.main()
