"""Submitted inspection round submitter name typo corrected.

Hand first, today 2027-01-11: round at Alpha Yard2506 inspected
2027-01-09 by Omar2506, status done, submitted today by
"Danna2506" typed for Dana2506. Review state: submitted, 1 round
awaiting review, submitted date 2027-01-11. Correcting the
submitter spelling with a written reason must leave the review
state and submitted date standing, name the old spelling and the
reason in the corrections history, and show Dana2506 on the round
page. Blank, the same name, and no reason are refused and nothing
is stored. A round not yet submitted has no submitter to correct.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionSubmitterTypoWd2506Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2506",
                "opened_date": "2026-11-02",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-09",
                "inspector": "Omar2506",
                "area": "Slab2506",
                "status": "done",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def correct(self, name: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/inspections/1/correct-submitter",
            {"submitted_by": name, "reason": reason},
        )
        return status, str(body)

    def test_submitter_typo_corrected_review_stands(self) -> None:
        status, body = self.correct("Dana2506", "spelling2506")
        self.assertFalse(status.startswith("303"), (status, body[-300:]))
        self.assertIn("not been submitted", body)

        self.post_ok("/inspections/1/submit", {"submitted_by": "Danna2506"})

        for name, reason in (
            ("", "spelling2506"),
            ("Danna2506", "spelling2506"),
            ("Dana2506", ""),
        ):
            status, body = self.correct(name, reason)
            self.assertFalse(status.startswith("303"), (name, status, body[-300:]))
            self.assertIn("Nothing was saved", body)

        status, body = self.correct("Dana2506", "name typed with double n2506")
        self.assertTrue(status.startswith("303"), (status, body[-300:]))

        page = self.get_ok("/inspections/1")
        self.assertIn("review: submitted", page)
        self.assertIn("Dana2506", page)
        self.assertIn("2027-01-11", page)

        audit = self.get_ok("/corrections")
        self.assertIn("Danna2506", audit)
        self.assertIn("Dana2506", audit)
        self.assertIn("name typed with double n2506", audit)


if __name__ == "__main__":
    unittest.main()
