"""Excavation inspection competent person typo (wd2476).

Hand calculation first (today 2027-01-11): EX-2476 opened
2027-01-09, depth 6.5 ft, shoring. Inspected today, safe to
enter, by "Danna2476" (typo for Dana2476): live 1, inspected
today, not inspected today 0, do-not-enter 0. Correcting the
name with a written reason leaves the result, date and counts
standing, names old -> new and the reason on the page, and
the CSV carries Dana2476. Blank, same name and no reason are
refused by name and store nothing.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationCompetentTypo2476Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Trench Site2476",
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
                "excavation_id": "EX-2476",
                "site_id": "1",
                "location": "North trench2476",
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
                "competent_person": "Danna2476",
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

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_inspection_competent",
            "inspection_id": "1",
            "competent_person": "Dana2476",
            "reason": "name misspelled2476",
        }
        fields.update(over)
        status, _h, body = self.c.post("/excavations/1", fields)
        return status, str(body)

    def test_competent_typo_corrected_result_stands(self) -> None:
        page = self.get_ok("/excavations/1")
        self.assertIn("Danna2476", page)
        self.assertIn("inspected today", page)

        for over, needle in (
            ({"competent_person": ""}, "competent_person is empty"),
            ({"competent_person": "Danna2476"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertIn("Danna2476", self.get_ok("/excavations/1"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/excavations/1")
        self.assertIn("2027-01-11 by Dana2476", page)
        self.assertIn("safe_to_enter", page)
        self.assertIn("inspected today", page)
        self.assertIn("Danna2476", page)  # old name in correction note
        self.assertIn("name misspelled2476", page)
        csv_body = self.get_ok("/excavations.csv")
        self.assertIn("Dana2476", csv_body)
        self.assertNotIn("Danna2476", csv_body)


if __name__ == "__main__":
    unittest.main()
