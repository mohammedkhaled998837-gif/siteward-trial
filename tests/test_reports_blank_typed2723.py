"""Month-end blank/control period/site in address refused by name.

Hand calc (today fixed 2027-04-15, site Alpha2723): blank start,
blank end, blank site, and space-only start each refuse naming the
blank field with no figures heading (never current month 2027-04-01
to 2027-04-15 or all sites substituted); VT around start names
U+000B, NEL around site names U+0085, no figures; CSV blank end
refuses, no file rows. Absence shows All sites 2027-04-01 to
2027-04-15; named March at Alpha (Arabic-Indic site, space/tab
padded dates) shows Alpha2723 2027-03-01 to 2027-03-31.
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


class ReportsBlankTyped2723Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Own2723",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Rana2723",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Alpha2723", opened_date="2027-01-01")
        )
        conn = sqlite3.connect(self.db)
        self.alpha = conn.execute(
            "SELECT id FROM sites WHERE name='Alpha2723'"
        ).fetchone()[0]
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def get(self, path: str) -> tuple[str, str]:
        status, _h, body = self.c.request("GET", path)
        return status, body

    def test_blank_and_control_refused_by_name_no_figures(self) -> None:
        cases = [
            ("/reports?start=&end=2027-03-31", "start"),
            ("/reports?start=2027-03-01&end=", "end"),
            ("/reports?start=2027-03-01&end=2027-03-31&site=", "site"),
            (f"/reports?start={quote(' ')}&end=2027-03-31", "start"),
        ]
        for path, field in cases:
            status, body = self.get(path)
            self.assertTrue(status.startswith("400"), (path, status))
            self.assertIn(f"Typed {field} is blank", body)
            self.assertNotIn("2027-04-01 to 2027-04-15", body)
            self.assertNotIn("Total hours worked", body)
        status, body = self.get(
            f"/reports?start={quote(chr(11) + '2027-03-01')}&end=2027-03-31"
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("start", body)
        self.assertIn("U+000B", body)
        self.assertNotIn("Total hours worked", body)
        status, body = self.get(
            "/reports?start=2027-03-01&end=2027-03-31&site="
            + quote(chr(0x85) + str(self.alpha))
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("site", body)
        self.assertIn("U+0085", body)
        self.assertNotIn("Alpha2723 — 2027-03-01", body)
        status, body = self.get("/reports.csv?start=2027-03-01&end=")
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("Typed end is blank", body)
        self.assertNotIn("period_start", body)

    def test_absent_and_named_show_figures(self) -> None:
        status, body = self.get("/reports")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("All sites — 2027-04-01 to 2027-04-15", body)
        arabic_site = str(self.alpha).translate(
            str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
        )
        status, body = self.get(
            f"/reports?start={quote(' 2027-03-01' + chr(9))}"
            f"&end={quote(chr(9) + '2027-03-31 ')}&site={quote(arabic_site)}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Alpha2723 — 2027-03-01 to 2027-03-31", body)
