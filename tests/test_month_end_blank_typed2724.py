"""Month-end blank/control period/site in the address refused by name.

Hand calc: today fixed 2027-04-15, one site Alpha2724. Absence opens
the current month for all sites: heading "All sites — 2027-04-01 to
2027-04-15". A named March period at the named site (also Arabic-Indic
and space/tab padded site spellings) shows "Alpha2724 — 2027-03-01 to
2027-03-31" and the CSV carries that period. A present blank start,
end or site is refused naming the blank field with no figures and no
CSV, never silently the current month / all sites; a control
character in a typed date or site is refused naming field and code.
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


class MonthEndBlankTyped2724Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Own2724",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Rana2724",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Alpha2724", opened_date="2027-01-01")
        )
        conn = sqlite3.connect(self.db)
        self.site = conn.execute(
            "SELECT id FROM sites WHERE name='Alpha2724'"
        ).fetchone()[0]
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def get(self, path: str) -> tuple[str, str]:
        status, _headers, body = self.c.request("GET", path)
        return status, body

    def test_blank_and_control_refused_named_no_figures(self) -> None:
        cases = [
            ("/reports?start=&end=2027-03-31", "start is blank"),
            ("/reports?start=2027-03-01&end=", "end is blank"),
            ("/reports?start=%20&end=2027-03-31", "start is blank"),
            ("/reports?start=2027-03-01&end=2027-03-31&site=", "site is blank"),
            (
                "/reports?start=" + quote("\x852027-03-01") + "&end=2027-03-31",
                "U+0085",
            ),
            (
                "/reports?start=2027-03-01&end=" + quote("2027-03-31\x0c"),
                "U+000C",
            ),
            (
                "/reports?start=2027-03-01&end=2027-03-31&site="
                + quote(f"\x0b{self.site}"),
                "U+000B",
            ),
            ("/reports/owner?month=2027-03&site=", "site is blank"),
        ]
        for path, named in cases:
            status, body = self.get(path)
            self.assertTrue(status.startswith("400"), (path, status))
            self.assertIn(named, body, path)
            self.assertNotIn("Alpha2724 — 2027-03-01 to 2027-03-31", body, path)
            self.assertNotIn("All sites — 2027-04-01 to 2027-04-15", body, path)
        status, body = self.get("/reports.csv?start=&end=2027-03-31")
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("start is blank", body)
        self.assertNotIn("period_start", body)

    def test_absent_and_named_show_as_before(self) -> None:
        status, body = self.get("/reports")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("All sites — 2027-04-01 to 2027-04-15", body)
        arabic_site = str(self.site).translate(
            str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
        )
        for site in (str(self.site), arabic_site, quote(f" {self.site}\t")):
            status, body = self.get(
                f"/reports?start=2027-03-01&end=2027-03-31&site={site}"
            )
            self.assertTrue(status.startswith("200"), (site, status))
            self.assertIn("Alpha2724 — 2027-03-01 to 2027-03-31", body, site)
        status, body = self.get(
            f"/reports.csv?start=2027-03-01&end=2027-03-31&site={self.site}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Alpha2724,2027-03-01,2027-03-31", body)


if __name__ == "__main__":
    unittest.main()
