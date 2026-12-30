"""Owner report blank/control month in the address read as typed.

Hand calc (today fixed 2027-05-03, current month 2027-05):
month= blank on draft and CSV refused 400 naming the blank
month, no DRAFT figures and no file; VT/NEL around 2027-04
refused naming U+000B/U+0085; absent month shows the 2027-05
draft; 2027-04 and Arabic-Indic 2027-04 show the April draft;
CSV 2027-04 produces the file.
"""

import os
import tempfile
import unittest
from datetime import date
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class OwnerMonthBlankTypedTests(unittest.TestCase):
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_blank_and_control_month_refused_by_name(self) -> None:
        for path in ("/reports/owner?month=", "/reports/owner.csv?month="):
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("400"), (path, status))
            self.assertIn("blank", body.lower(), path)
            self.assertIn("month", body.lower(), path)
            self.assertNotIn("DRAFT, not issued", body, path)
        for month, code in (("\x0b2027-04", "U+000B"), ("2027-04\x85", "U+0085")):
            status, _h, body = self.c.request(
                "GET", f"/reports/owner?month={quote(month)}"
            )
            self.assertTrue(status.startswith("400"), (code, status))
            self.assertIn(code, body)
            self.assertNotIn("DRAFT, not issued", body)

    def test_absent_and_named_month_show_as_before(self) -> None:
        status, _h, body = self.c.request("GET", "/reports/owner")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-05", body)
        self.assertIn("DRAFT, not issued", body)
        for month in ("2027-04", "٢٠٢٧-٠٤"):
            status, _h, body = self.c.request(
                "GET", f"/reports/owner?month={quote(month)}"
            )
            self.assertTrue(status.startswith("200"), (month, status))
            self.assertIn("DRAFT, not issued", body)
        status, _h, _body = self.c.request("GET", "/reports/owner.csv?month=2027-04")
        self.assertTrue(status.startswith("200"), status)
