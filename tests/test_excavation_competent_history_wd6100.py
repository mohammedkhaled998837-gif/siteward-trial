"""Excavation inspection competent-person history keeps corrections.

Hand calculation first (today 2027-01-11): EX-6100 opened
2027-01-09, depth 6.5 ft, shoring. It is inspected today and
found safe to enter by "Danna6100": live 1, inspected today,
do-not-enter 0. Correcting the competent person first to
"Dana6100" and then to "Dana Adel6100", each with its own
written reason, must leave the result, inspection date and
counts standing, and both corrections must stay named
old -> new with their reasons on the excavation page; the
second correction must not erase the first. A correction
without a reason is refused and stores nothing.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationCompetentHistoryWd6100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Trench Site6100",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-6100",
                "site_id": "1",
                "location": "North trench6100",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-09",
                "notes": "",
            },
        )
        self.post_ok(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": "Danna6100",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )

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

    def correct(self, name: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/excavations/1",
            {
                "form": "correct_inspection_competent",
                "inspection_id": "1",
                "competent_person": name,
                "reason": reason,
            },
        )
        return status, str(body)

    def test_second_competent_correction_keeps_first(self) -> None:
        page = self.get_ok("/excavations/1")
        self.assertIn("2027-01-11 by Danna6100", page)
        self.assertIn("safe_to_enter", page)
        self.assertIn("inspected today", page)

        status, _body = self.correct("Dana6100", "first spelling6100")
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/excavations/1")
        self.assertIn("2027-01-11 by Dana6100", page)
        self.assertIn("Danna6100 -&gt; Dana6100", page)
        self.assertIn("first spelling6100", page)

        status, body = self.correct("Dana Adel6100", "")
        self.assertIn("reason is empty", body)
        self.assertIn("2027-01-11 by Dana6100", self.get_ok("/excavations/1"))

        status, _body = self.correct("Dana Adel6100", "full name6100")
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/excavations/1")
        self.assertIn("2027-01-11 by Dana Adel6100", page)
        self.assertIn("safe_to_enter", page)
        self.assertIn("inspected today", page)
        # Both corrections stay named; the second must not erase
        # the first.
        self.assertIn("Danna6100 -&gt; Dana6100", page)
        self.assertIn("first spelling6100", page)
        self.assertIn("Dana6100 -&gt; Dana Adel6100", page)
        self.assertIn("full name6100", page)


if __name__ == "__main__":
    unittest.main()
