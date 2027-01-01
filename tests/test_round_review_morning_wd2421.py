"""Rounds awaiting review or rework stay named on Today.

Hand first, today 2027-01-11:
- Deck2421 inspected and submitted 2027-01-08 by Nadia2421:
  awaiting review 3 days.
- Yard2421 inspected/submitted 2027-01-09, returned 2027-01-10:
  awaiting rework 1 day.
- Store2421 done, never submitted: absent.
Resubmitting Yard2421 clears rework; returning Deck2421 moves
it to awaiting rework. No deadline is assumed.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class RoundReviewMorningWd2421Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.day = date(2027, 1, 8)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.day))
        self.post_ok("/sites", {"name": "Alpha Yard2421", **SITE})
        self.round("2027-01-08", "Deck2421")
        self.post_ok("/inspections/1/submit", {"submitted_by": "Nadia2421"})
        self.day = date(2027, 1, 9)
        self.round("2027-01-09", "Yard2421")
        self.post_ok("/inspections/2/submit", {"submitted_by": "Omar2421"})
        self.day = date(2027, 1, 10)
        self.post_ok(
            "/inspections/2/return",
            {"reason": "Photos missing2421", "returned_by": "Mona2421"},
        )
        self.round("2027-01-10", "Store2421")
        self.day = date(2027, 1, 11)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def round(self, day: str, area: str) -> None:
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": day,
                "inspector": "Nadia2421",
                "area": area,
                "status": "done",
                "notes": "",
            },
        )

    def test_rounds_awaiting_review_and_rework_named(self) -> None:
        today = self.get_ok("/")
        self.assertIn("Inspection rounds awaiting review", today)
        self.assertIn("Deck2421", today)
        self.assertIn("Alpha Yard2421", today)
        self.assertIn("submitted 2027-01-08 by Nadia2421", today)
        self.assertIn("awaiting review 3 days", today)
        self.assertIn("Inspection rounds awaiting rework", today)
        self.assertIn("Yard2421", today)
        self.assertIn("returned 2027-01-10 by Mona2421", today)
        self.assertIn("Photos missing2421", today)
        self.assertIn("awaiting rework 1 day", today)
        self.assertNotIn("Store2421", today)
        # Reopening the app keeps both named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.day))
        today = self.get_ok("/")
        self.assertIn("Deck2421", today)
        self.assertIn("Yard2421", today)
        # Resubmitting clears rework, now awaiting review.
        self.post_ok("/inspections/2/resubmit", {"submitted_by": "Omar2421"})
        today = self.get_ok("/")
        self.assertNotIn("awaiting rework 1 day", today)
        self.assertIn("Yard2421", today)
        self.assertIn("awaiting review 0 days", today)
        # Returning the first moves it to awaiting rework.
        self.post_ok(
            "/inspections/1/return",
            {"reason": "Counts unclear2421", "returned_by": "Mona2421"},
        )
        today = self.get_ok("/")
        self.assertIn("Deck2421", today)
        self.assertIn("awaiting rework 0 days", today)
        self.assertNotIn("awaiting review 3 days", today)


if __name__ == "__main__":
    unittest.main()
