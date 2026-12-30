"""Owner report typed month spellings refused by name.

Hand calc: month 2_27-04 (int() reads year 227), 2027-+4 and
2027-13 refused on the draft naming the typed value, no figures;
CSV +027-04 refused naming it, no file; issue 2_27-04 refused
naming it, issued rows 0. Arabic-Indic 2027-04 shows the April
2027 draft; clean 2027-04 issues, rows 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class OwnerMonthTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Owner Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Riverside Tower", opened_date="2027-01-01")
        self.c.post("/sites", fields)
        self.site = self.sql("SELECT id FROM sites")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple = ()) -> list:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def rows(self) -> int:
        return self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='owner'")[0][0]

    def test_typed_spellings_refused_by_name_nothing_frozen(self) -> None:
        for month in ("2_27-04", "2027-+4", "2027-13"):
            status, _h, body = self.c.request(
                "GET", f"/reports/owner?month={quote(month)}&site={self.site}"
            )
            self.assertTrue(status.startswith("400"), (month, status))
            self.assertIn(month, body)
            self.assertNotIn("DRAFT, not issued", body)
        status, _h, body = self.c.request(
            "GET", f"/reports/owner.csv?month={quote('+027-04')}&site={self.site}"
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("+027-04", body)
        _s, _h, body = self.c.post(
            "/reports/owner/issue",
            {
                "month": "2_27-04",
                "site": str(self.site),
                "issuer": "Layla Mansour",
                "cutoff": "2027-05-03",
                "narrative_choice": "none",
                "narrative": "",
                "names_choice": "no",
                "reason": "",
            },
        )
        self.assertIn("2_27-04", body)
        self.assertEqual(self.rows(), 0)

    def test_arabic_indic_and_clean_month_record(self) -> None:
        status, _h, body = self.c.request(
            "GET", f"/reports/owner?month={quote('٢٠٢٧-٠٤')}&site={self.site}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("DRAFT, not issued", body)
        status, _h, _b = self.c.post(
            "/reports/owner/issue",
            {
                "month": "2027-04",
                "site": str(self.site),
                "issuer": "Layla Mansour",
                "cutoff": "2027-05-03",
                "narrative_choice": "none",
                "narrative": "",
                "names_choice": "no",
                "reason": "",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.rows(), 1)
