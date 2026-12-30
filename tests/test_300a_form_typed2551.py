"""A typed unknown ``form`` value on the Form 300A POST is refused
by name instead of silently falling through to certification.

Hand example: Riverside2551, year 2034, avg 77, hours 123456,
certified by Real2551. ``form=banana`` and ``form=CLEAR`` refuse
400 naming the typed value with zero summary rows; no ``form``
field certifies (303, one row); ``form=banana`` again leaves the
certification standing; ``form=clear`` clears it; empty ``form=``
certifies again.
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
    "certified_by": "Real2551",
    "certified_title": "President",
    "certified_phone": "512-555-2551",
    "certified_date": "2035-01-15",
}


class Form300aTyped2551Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2035, 1, 20)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        status, _h, _b = self.c.post(
            "/sites",
            {
                "name": "Riverside2551",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def certified_by(self) -> list[tuple[str]]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(
                "SELECT certified_by FROM annual_summaries ORDER BY site_id"
            ).fetchall()
        finally:
            conn.close()

    def test_unknown_typed_form_refused_named_never_certifies(self) -> None:
        for typed in ("banana", "CLEAR"):
            status, _h, body = self.c.post(
                "/forms/300a?site=1&year=2034", dict(VALID, form=typed)
            )
            self.assertTrue(status.startswith("400"), (typed, status))
            self.assertIn(typed, body)
            self.assertEqual(self.certified_by(), [])

        status, _h, _b = self.c.post("/forms/300a?site=1&year=2034", VALID)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.certified_by(), [("Real2551",)])

        status, _h, body = self.c.post(
            "/forms/300a?site=1&year=2034", dict(VALID, form="banana")
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("banana", body)
        self.assertEqual(self.certified_by(), [("Real2551",)])

        status, _h, _b = self.c.post("/forms/300a?site=1&year=2034", {"form": "clear"})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.certified_by(), [("",)])

        status, _h, _b = self.c.post(
            "/forms/300a?site=1&year=2034", dict(VALID, form="")
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.certified_by(), [("Real2551",)])


if __name__ == "__main__":
    unittest.main()
