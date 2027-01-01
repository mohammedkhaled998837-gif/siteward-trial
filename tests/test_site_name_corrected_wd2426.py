"""Site name corrected after the month was issued.

Hand first: Jan 2027, site typed "Alpha Yrad2426", 8000 hours,
one case 2027-01-10. TRIR = 200000/8000 = 25.00.
Issue January, then correct the name to "Alpha Yard2426" on the
site screen. Issued copy stays byte-identical (sans tokens) with
the typo; current pages name the corrected site; 8000/1/25.00
unchanged; old -> new named on the site page.
"""

import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "is_establishment": "1",
    "opened_date": "2027-01-01",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "shared_log_with": "",
    "street_address": "1 Yard Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "industry_description": "Construction",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
}


class SiteNameCorrectedWd2426Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Name Co2426",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2426",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post("/sites", {"name": "Alpha Yrad2426", **SITE})
        self.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "hours.csv",
                    (
                        b"site,period_start,period_end,hours_worked\n"
                        b"Alpha Yrad2426,2027-01-01,2027-01-31,8000\n"
                    ),
                )
            },
            ok200=True,
        )
        self.post(
            "/incidents/new",
            {
                "worker_employee_id": "",
                "employee_name": "Sara2426",
                "site_id": "1",
                "incident_date": "2027-01-10",
                "learned_date": "2027-01-10",
                "location": "Yard",
                "description": "Cut2426",
                "body_part": "arm",
                "object_substance": "tool",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path, fields, files=None, ok200=False):
        status, headers, body = self.c.post(path, fields, files=files)
        allowed = ("303", "200") if ok200 else ("303",)
        self.assertTrue(status.startswith(allowed), (path, status, body[:400]))
        return headers, body

    def get(self, path):
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[:400]))
        return body

    def test_site_name_corrected_issued_frozen(self) -> None:
        headers, _ = self.post(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        issued_url = headers["Location"]
        issued = self.get(issued_url)
        self.assertIn("8000", issued)
        self.assertIn("25.00", issued)

        self.post("/sites/1", {"name": "Alpha Yard2426", **SITE})

        def sans(body: str) -> str:
            return re.sub(
                r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+',
                r"\g<1>TOKEN",
                body,
            )

        self.assertEqual(sans(issued), sans(self.get(issued_url)))
        site = self.get("/sites/1")
        self.assertIn("Alpha Yard2426", site)
        # The correction itself is named where the user works.
        self.assertIn("Alpha Yrad2426", site)
        quarter = self.get("/reports/quarter?year=2027&quarter=1")
        self.assertIn("8000", quarter)
        self.assertIn("25.00", quarter)
        self.assertIn("Alpha Yard2426", self.get("/incidents/1"))


if __name__ == "__main__":
    unittest.main()
