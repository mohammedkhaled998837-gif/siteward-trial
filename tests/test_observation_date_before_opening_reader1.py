"""Editing an observation's date before its site opened is refused
(reader round 62).

Hand expectation (today 2027-01-20): Alpha opened 2027-01-05 and
the observation was observed 2027-01-10. Recording a finding dated
2027-01-04, the day before opening, is already refused; editing the
standing observation's date to 2027-01-04 must be refused the same
way, naming both dates, and the stored date stays 2027-01-10.
Editing the date to the opening day 2027-01-05 still records.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationDateBeforeOpeningReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 20)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha reader1",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO inspections(site_id, inspection_date, inspector,"
            " status, round_id) VALUES(1, '2027-01-10', 'Mona', 'done', 1)"
        )
        conn.execute(
            "INSERT INTO observations(inspection_id, site_id, observed_date,"
            " observer, location, severity, description) VALUES"
            "(1, 1, '2027-01-10', 'Mona', 'Deck', 'high', 'pin missing')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def observed(self) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT observed_date FROM observations ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def edit_date(self, observed: str) -> tuple[str, Any, str]:
        return self.c.post(
            "/observations/1/edit",
            {
                "description": "pin missing",
                "location": "Deck",
                "severity": "high",
                "observer": "Mona",
                "observed_date": observed,
            },
        )

    def test_edit_date_before_opening_refused(self) -> None:
        status, _h, body = self.edit_date("2027-01-04")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("2027-01-04", body)
        self.assertIn("2027-01-05", body)
        self.assertEqual(self.observed(), [("2027-01-10",)])
        status, _h, body = self.edit_date("2027-01-05")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.observed(), [("2027-01-05",)])


if __name__ == "__main__":
    unittest.main()
