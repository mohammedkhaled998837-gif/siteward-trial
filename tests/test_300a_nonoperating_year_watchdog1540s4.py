"""300A for a year the establishment did not operate is refused.

Hand expectation first (today 2027-01-11): the site opened
2026-06-01, so it operated 0 days in 2025 (opened after
2025-12-31). Saving or certifying the 2025 summary with average
24 employees and 46088 hours (46088/24 = 1920.33, under the
8760 ITA check, so the figures themselves are valid) must be
refused naming year 2025 and the opened date, with nothing
saved; the same figures for 2026, the year it opened in,
certified 2027-01-10, stand. A second site opened 2025-01-01
and closed 2026-12-31 operated 0 days in 2027, so its 2027
summary is refused naming the closed date, while its 2026
summary stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FORM = {
    "annual_average_employees": "24",
    "total_hours_worked": "46088",
    "certified_by": "Dana Executive",
    "certified_title": "President",
    "certified_phone": "512-555-0100",
    "certified_date": "2027-01-10",
}


def site_form(name: str, opened: str) -> dict[str, str]:
    return {
        "name": name,
        "street_address": "9 Dock Rd",
        "city": "Springfield",
        "state": "IL",
        "zip": "62701",
        "naics_code": "236220",
        "ein_number": "123456789",
        "size_code": "21",
        "establishment_type": "1",
        "opened_date": opened,
        "expected_duration": "one_year_or_longer",
        "log_arrangement": "own_log",
        "is_establishment": "1",
    }


class NonOperatingYear300ATests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Opened Mid 2026 Site", "2026-06-01"),
            ("Closed End 2026 Site", "2025-01-01"),
        ):
            status, _h, body = self.c.post("/sites", site_form(name, opened))
            self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/sites/2/close",
            {"closed_date": "2026-12-31", "closure_reason": "work finished"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_ghost_years_refused_operating_years_stand(self) -> None:
        # Year before the site opened: refused, nothing saved.
        status, _h, body = self.c.post("/forms/300a?site=1&year=2025", FORM)
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2025", body)
        self.assertIn("2026-06-01", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM annual_summaries")[0][0], 0)

        # A draft for the ghost year is refused the same way.
        draft = dict(
            FORM,
            certified_by="",
            certified_title="",
            certified_phone="",
            certified_date="",
        )
        status, _h, body = self.c.post("/forms/300a?site=1&year=2025", draft)
        self.assertFalse(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM annual_summaries")[0][0], 0)

        # Control: the year it opened in stands certified.
        status, _h, body = self.c.post("/forms/300a?site=1&year=2026", FORM)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        # Year after the second site closed: refused by name.
        status, _h, body = self.c.post("/forms/300a?site=2&year=2027", FORM)
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2027", body)
        self.assertIn("2026-12-31", body)

        # Control: its last operating year stands.
        status, _h, body = self.c.post("/forms/300a?site=2&year=2026", FORM)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        self.assertEqual(
            self.sql("SELECT site_id, year FROM annual_summaries ORDER BY site_id"),
            [(1, 2026), (2, 2026)],
        )


if __name__ == "__main__":
    unittest.main()
