"""Annual report year is read as typed, never silently respelled.

Hand calc: harness today is 2027-01-15, so the absent year shows
2027. The Arabic-Indic spelling of 2026 reads canonically as 2026.
Spellings int() silently accepts ("2_026" = 2026, "+2027" = 2027)
are refused naming the typed value, with no annual figures shown
and zero issued rows after a refused issue.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class AnnualYearTypedTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))

    def tearDown(self):
        os.unlink(self.db)

    def issued(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT COUNT(*) FROM issued_reports").fetchone()[0]
        conn.close()
        return rows

    def test_typed_spellings_refused_by_name_no_figures(self):
        for typed, encoded in (("2_026", "2_026"), ("+2027", "%2B2027")):
            _s, _h, body = self.c.request("GET", f"/reports/annual?year={encoded}")
            self.assertIn(typed, body, typed)
            self.assertIn("is not a calendar year", body, typed)
            self.assertNotIn("All sites combined", body, typed)

    def test_issue_typed_spelling_refused_nothing_issued(self):
        _s, _h, body = self.c.post(
            "/reports/annual/issue", {"year": "+2027", "reason": ""}
        )
        self.assertIn("+2027", body)
        self.assertIn("is not a calendar year", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.issued(), 0)

    def test_arabic_indic_and_absent_year_read_as_before(self):
        _s, _h, body = self.c.request("GET", "/reports/annual?year=٢٠٢٦")
        self.assertIn("Annual report — 2026", body)
        _s, _h, body = self.c.request("GET", "/reports/annual")
        self.assertIn("Annual report — 2027", body)
