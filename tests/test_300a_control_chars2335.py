"""Form 300A certifier and change_reason refuse control characters.

Length caps guard size on certified_by/title/phone (300) and the
ITA change_reason (100), not character class: a pasted column
shift froze NUL/escape bytes into the certifier printed on the
posted 300A face and into the ITA change_reason column. Each
poisoned field is refused by name with its U+ code, all at once,
and nothing is saved; tab and clean English record whole.

Hand example: one site, year 2034, avg 77, hours 123456. A save
poisoning all four fields names all four and leaves zero summary
rows; the same save clean in English with a tab records one row
whole.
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
    "certified_by": "Exec Name",
    "certified_title": "President",
    "certified_phone": "512-555-0100",
    "certified_date": "2035-01-15",
    "change_reason": "corrected totals",
}


class Form300aControlCharsTests(unittest.TestCase):
    def setUp(self):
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
                "name": "Quay",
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

    def tearDown(self):
        os.unlink(self.db)

    def rows(self):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(
                "SELECT certified_by, certified_title, certified_phone,"
                " change_reason FROM annual_summaries ORDER BY site_id, year"
            ).fetchall()
        finally:
            conn.close()

    def test_poisoned_fields_refused_named_all_at_once_nothing_saved(self):
        status, _h, body = self.c.post(
            "/forms/300a?site=1&year=2034",
            dict(
                VALID,
                certified_by="Exec\x00Name",
                certified_title="Pres\x07ident",
                # Trailing VT: strip would hide it, the guard reads
                # the value as typed.
                certified_phone="512-555-0100\x0b",
                change_reason="corrected\x1btotals",
            ),
        )
        self.assertFalse(status.startswith("303"), status)
        for word in (
            "certified_by",
            "U+0000",
            "certified_title",
            "U+0007",
            "certified_phone",
            "U+000B",
            "change_reason",
            "U+001B",
        ):
            self.assertIn(word, body)
        self.assertEqual(self.rows(), [])

    def test_clean_name_and_tab_record_whole(self):
        status, _h, _b = self.c.post(
            "/forms/300a?site=1&year=2034",
            dict(
                VALID,
                certified_by="Layla Mansour",
                certified_title="Safety\tmanager",
                change_reason="Totals correction",
            ),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.rows(),
            [("Layla Mansour", "Safety\tmanager", "512-555-0100", "Totals correction")],
        )
        # A later poisoned save leaves the recorded row untouched.
        status, _h, body = self.c.post(
            "/forms/300a?site=1&year=2034",
            dict(VALID, certified_by="Exec\x7fName"),
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("U+007F", body)
        self.assertEqual(self.rows()[0][0], "Layla Mansour")


if __name__ == "__main__":
    unittest.main()
