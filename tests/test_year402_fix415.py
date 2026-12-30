"""Breaker 402 year/forms defects (task 415): a ghost site in the
year/forms/ITA URLs must be refused by name instead of silently
falling back to the first establishment (certification was written
to, and cleared from, the wrong site), and 300A values must be
validated before they are stored or frozen into a certification
(average/hours whole numbers above zero, certification all-or-none
with a real date, text caps).

Hand example: Alpha415 site 1, Beta415 site 2; a valid save for
Beta415 2034 avg 77 hours 123456 certified by Real415 stays on
site 2 whatever ghost URLs are thrown at it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

VALID = {
    "annual_average_employees": "77",
    "total_hours_worked": "123456",
    "certified_by": "Real415",
    "certified_title": "President",
    "certified_phone": "512-555-0415",
    "certified_date": "2035-01-15",
}


class Year402Fix415Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2035, 1, 20)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Alpha415", "Beta415"):
            status, _h, _b = self.c.post(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 River Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "industry_description": "Commercial building construction",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": "2030-01-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
            self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.c.post("/forms/300a?site=2&year=2034", VALID)
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query).fetchall()
        finally:
            conn.close()

    def summaries(self):
        return self.sql(
            "SELECT site_id, year, annual_average_employees, "
            "total_hours_worked, certified_by FROM annual_summaries "
            "ORDER BY site_id"
        )

    def test_ghost_site_refused_named_everywhere(self):
        for ghost in ("999415", "garbage415", "0", "-1"):
            for path in (
                "/year",
                "/forms/300",
                "/forms/300a",
                "/forms/privacy-list",
                "/ita/300a.csv",
                "/ita/cases.csv",
            ):
                status, _h, body = self.c.request(
                    "GET", f"{path}?site={ghost}&year=2034"
                )
                self.assertTrue(status.startswith("404"), (path, ghost, status))
                self.assertIn(ghost, body)
                self.assertIn("does not exist", body)
                self.assertNotIn("Alpha415", body)
        # Ghost certify and ghost clear write nothing anywhere.
        status, _h, body = self.c.post(
            "/forms/300a?site=999415&year=2034", dict(VALID, certified_by="Ghost415")
        )
        self.assertTrue(status.startswith("404"), status)
        self.assertIn("999415", body)
        status, _h, _b = self.c.post(
            "/forms/300a?site=999415&year=2034", {"form": "clear"}
        )
        self.assertTrue(status.startswith("404"), status)
        self.assertEqual(self.summaries(), [(2, 2034, "77", "123456", "Real415")])
        # No site parameter still shows the first establishment.
        status, _h, body = self.c.request("GET", "/year?year=2034")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Alpha415", body)

    def test_300a_values_validated_nothing_saved(self):
        bad = [
            {"annual_average_employees": "-5"},
            {"annual_average_employees": "abc415"},
            {"annual_average_employees": "NaN"},
            {"annual_average_employees": "1e400"},
            {"annual_average_employees": ""},
            {"annual_average_employees": "7.5"},
            {"total_hours_worked": "-1000"},
            {"total_hours_worked": "xyz415"},
            {"total_hours_worked": "1e400"},
            {"total_hours_worked": ""},
            {"total_hours_worked": "9" * 30},
            {"certified_date": "garbage415"},
            {"certified_date": "2099-01-01"},
            {"certified_date": "2033-12-31"},
            {"certified_title": ""},
            {"certified_phone": ""},
            {"certified_date": ""},
            {"certified_by": "x" * 100415},
            {"certified_title": "x" * 301},
            {"certified_phone": "x" * 301},
            # hours/average must stay under the ITA 8760 check
            {"annual_average_employees": "1", "total_hours_worked": "9000"},
        ]
        for extra in bad:
            status, _h, body = self.c.post(
                "/forms/300a?site=2&year=2034", dict(VALID, **extra)
            )
            self.assertFalse(status.startswith("303"), (extra, status))
            self.assertIn("Nothing was saved", body, extra)
            self.assertEqual(
                self.summaries(), [(2, 2034, "77", "123456", "Real415")], extra
            )
        # Certification fields without a certifier are refused too.
        status, _h, body = self.c.post(
            "/forms/300a?site=2&year=2034", dict(VALID, certified_by="")
        )
        self.assertIn("Nothing was saved", body)
        self.assertIn("certified_by", body)
        self.assertEqual(self.summaries(), [(2, 2034, "77", "123456", "Real415")])
        # Draft employment info without any certification still saves.
        status, _h, _b = self.c.post(
            "/forms/300a?site=1&year=2034",
            {
                "annual_average_employees": "10",
                "total_hours_worked": "20000",
                "certified_by": "",
                "certified_title": "",
                "certified_phone": "",
                "certified_date": "",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.summaries()[0], (1, 2034, "10", "20000", ""))
        # All errors named at once.
        status, _h, body = self.c.post(
            "/forms/300a?site=2&year=2034",
            {
                "annual_average_employees": "abc415",
                "total_hours_worked": "-1",
                "certified_by": "Real415",
                "certified_title": "",
                "certified_phone": "",
                "certified_date": "garbage415",
            },
        )
        for word in (
            "annual_average_employees",
            "total_hours_worked",
            "certified_title",
            "certified_phone",
            "certified_date",
        ):
            self.assertIn(word, body)


if __name__ == "__main__":
    unittest.main()
