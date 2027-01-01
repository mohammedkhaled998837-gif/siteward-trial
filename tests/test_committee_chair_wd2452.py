"""Committee chair recorded wrong, corrected from the screen.

Hand expectation, written before running. Today 2027-01-11.
Alpha Yard2452 meeting SC-2452A held 2026-12-08, cadence 30:
next due 2027-01-07, 4 days overdue, named on Today.
Chair recorded "Dina2452"; the chair was Dalia2452. Correcting
with a written reason names Dalia2452 on the detail page, Today
and the meeting CSV, keeps the old name and reason named on the
detail page, and moves nothing: due 2027-01-07, 4 days overdue.
Same chair, blank chair and no reason are refused by name and
nothing is stored.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeChairWd2452Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2452",
                "opened_date": "2026-11-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-2452A",
                "site_id": "1",
                "meeting_date": "2026-12-08",
                "chair": "Dina2452",
                "cadence_days": "30",
                "notes": "committee",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def correct(self, chair: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/committee/1",
            {"form": "correct_chair", "chair": chair, "reason": reason},
        )
        return str(status), str(body)

    def test_chair_corrected_counts_stand(self) -> None:
        body = self.get("/")
        self.assertIn("SC-2452A", body)
        self.assertIn("chair Dina2452", body)
        self.assertIn("4 days overdue", body)

        status, _body = self.correct("Dalia2452", "Minutes signed by Dalia2452")
        self.assertTrue(status.startswith(("200", "303")), status)

        detail = self.get("/committee/1")
        self.assertIn("Chair: Dalia2452", detail)
        self.assertIn("Dina2452", detail)
        self.assertIn("Minutes signed by Dalia2452", detail)
        self.assertIn("next meeting due 2027-01-07", detail)

        body = self.get("/")
        self.assertIn("chair Dalia2452", body)
        self.assertNotIn("Dina2452", body)
        self.assertIn("4 days overdue", body)

        csv_body = self.get("/committee/1.csv")
        self.assertIn("Dalia2452", csv_body)
        # wd2547: the old chair is now named in the CSV correction_note
        # history column, with its reason; the chair column stands.
        self.assertIn("Dina2452 -> Dalia2452", csv_body)

        # Refusals store nothing.
        for chair, reason in (
            ("Dalia2452", "again2452"),
            ("", "blank2452"),
            ("Mona2452", ""),
        ):
            status, body = self.correct(chair, reason)
            self.assertFalse(status.startswith("303"), (chair, status))
            self.assertIn("Dalia2452", self.get("/committee/1"))
        self.assertNotIn("Mona2452", self.get("/committee/1"))


if __name__ == "__main__":
    unittest.main()
