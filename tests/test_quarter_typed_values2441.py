"""Quarter report refuses bad typed year/quarter by name.

A bad quarter must not be blamed on the year, both typed values are
named when both are wrong, spellings int() silently accepts
("2_026", "+2027") are refused naming the typed value, and
Arabic-Indic digits are read canonically as elsewhere. Nothing is
issued on a refused POST.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class QuarterTypedValuesTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def issued(self) -> int:
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT COUNT(*) FROM issued_reports").fetchone()[0]
        conn.close()
        return int(rows)

    def test_get_names_the_typed_value_that_is_wrong(self) -> None:
        _s, _h, body = self.c.request("GET", "/reports/quarter?year=2027&quarter=9")
        self.assertIn("quarter &#x27;9&#x27;", body)
        self.assertNotIn("that year is not a calendar year", body)

        _s, _h, body = self.c.request("GET", "/reports/quarter?year=2_026&quarter=1")
        self.assertIn("year &#x27;2_026&#x27;", body)
        self.assertNotIn("Quarterly report — Q1 2026", body)

        _s, _h, body = self.c.request("GET", "/reports/quarter?year=abc&quarter=9")
        self.assertIn("year &#x27;abc&#x27;", body)
        self.assertIn("quarter &#x27;9&#x27;", body)

    def test_get_arabic_digits_read_canonically(self) -> None:
        _s, _h, body = self.c.request("GET", "/reports/quarter?year=٢٠٢٧&quarter=١")
        self.assertIn("Quarterly report — Q1 2027", body)

    def test_issue_refuses_by_name_and_saves_nothing(self) -> None:
        _s, _h, body = self.c.post(
            "/reports/quarter/issue",
            {"year": "2027", "quarter": "9", "reason": ""},
        )
        self.assertIn("quarter &#x27;9&#x27;", body)
        self.assertEqual(self.issued(), 0)

        _s, _h, body = self.c.post(
            "/reports/quarter/issue",
            {"year": "+2027", "quarter": "1", "reason": ""},
        )
        self.assertIn("year &#x27;+2027&#x27;", body)
        self.assertEqual(self.issued(), 0)


if __name__ == "__main__":
    unittest.main()
