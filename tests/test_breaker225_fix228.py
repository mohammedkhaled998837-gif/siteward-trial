"""Task 228: breaker225 defects.

B1 ghost POSTs (hours/photo/site/worker) must be named 404, not silent
303. B2 bad year param must be a named error, not 500. B3 settings
company_name huge must be refused, nothing saved. B4 owner CSV must
neutralise formula-leading fields (= + - @).
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

SETTINGS = {
    "rule_set": "US-OSHA-1904",
    "company_name": "Co228",
    "import_date_format": "DMY",
    "hours_grain": "site",
    "trir_numerator": "HIJ",
    "safety_manager_name": "Mgr228",
    "safety_manager_since": "2027-01-01",
}


class Breaker225FixTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post("/settings", SETTINGS)

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def test_b1_ghost_posts_named_404(self):
        for path, data, name in (
            ("/hours/99999/edit", {"hours": "5"}, "99999"),
            ("/hours/99999/delete", {}, "99999"),
            ("/photos/99999/delete", {}, "99999"),
            ("/sites/99999/delete", {}, "99999"),
            ("/workers/NOPE228/delete", {}, "NOPE228"),
        ):
            status, _h, body = self.c.post(path, data)
            self.assertTrue(status.startswith("404"), (path, status))
            self.assertIn("not found", body.lower(), path)
            self.assertIn(name, body, path)

    def test_b2_bad_year_named_not_500(self):
        for path in (
            "/year?year=abc",
            "/year?year=2027.5",
            "/forms/300a?year=abc",
            "/ita/300a.csv?year=abc",
            "/ita/cases.csv?year=abc",
            "/ita/300a-all.csv?year=abc",
            "/ita/cases-all.csv?year=abc",
        ):
            status, _h, body = self.c.request("GET", path)
            self.assertFalse(status.startswith("500"), (path, status))
            self.assertIn("year", body.lower(), path)

    def test_b3_huge_company_name_refused(self):
        status, _h, body = self.c.post(
            "/settings", dict(SETTINGS, company_name="N" * 100000)
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("too long", body)
        self.assertEqual(
            self.sql("SELECT value FROM settings WHERE key='company_name'"),
            [("Co228",)],
        )

    def test_b4_owner_csv_formula_neutralised(self):
        self.c.post(
            "/sites",
            dict(SITE_ANSWERS, name="+SUM(A1:A9)228", opened_date="2027-01-01"),
        )
        site = self.sql("SELECT id FROM sites")[0][0]
        status, _h, body = self.c.request(
            "GET", f"/reports/owner.csv?month=2027-04&site={site}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertNotIn('"+SUM', body)
        self.assertNotIn(",+SUM", body)
        self.assertIn("'+SUM(A1:A9)228", body)


if __name__ == "__main__":
    unittest.main()
