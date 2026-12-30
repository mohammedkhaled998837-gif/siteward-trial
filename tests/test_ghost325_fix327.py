"""Task 327: breaker325 defects.

1. Quarter year out of range must be a named error, not 500.
2. Ghost plan item event 500; bad plan month/as_of and bad companies
   site param silent 200 — all must name the error.
3. Ghost POSTs (import confirm/reverse, site close, inspection /
   observation / action withdraw, incident withdraw/restore) must be
   named 404, not silent 303, and write no phantom audit rows.
4. Site name over 300 chars refused, nothing saved.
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
    "company_name": "Co327",
    "import_date_format": "DMY",
    "hours_grain": "site",
    "trir_numerator": "HIJ",
    "safety_manager_name": "Mgr327",
    "safety_manager_since": "2027-01-01",
}


class Ghost325FixTests(unittest.TestCase):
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

    def test_quarter_year_out_of_range_named_not_500(self):
        for year in ("99999", "0", "-325", "10000"):
            status, _h, body = self.c.request(
                "GET", f"/reports/quarter?year={year}&quarter=1"
            )
            self.assertFalse(status.startswith("500"), (year, status))
            self.assertIn("year", body.lower(), year)
            status, _h, body = self.c.post(
                "/reports/quarter/issue",
                {"year": year, "quarter": "1", "reason": "x327"},
            )
            self.assertFalse(status.startswith("500"), (year, status))
            self.assertIn("year", body.lower(), year)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM issued_reports"), [(0,)])
        status, _h, _b = self.c.request("GET", "/reports/quarter?year=2030&quarter=1")
        self.assertTrue(status.startswith("200"), status)

    def test_plan_and_companies_bad_params_named(self):
        status, _h, body = self.c.post(
            "/plan/items/99999/event", {"due_date": "2027-06-01", "trigger": "rain327"}
        )
        self.assertTrue(status.startswith("404"), status)
        self.assertIn("99999", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(0,)])
        for path, needle in (
            ("/plan?month=garbage327", "garbage327"),
            ("/plan?month=2030-13&as_of=xyz327", "2030-13"),
            ("/plan?month=2030-06&as_of=xyz327", "xyz327"),
            ("/companies?site=garbage327", "garbage327"),
            ("/companies?site=99999", "99999"),
        ):
            status, _h, body = self.c.request("GET", path)
            self.assertFalse(status.startswith("500"), (path, status))
            self.assertIn(needle, body, path)
            self.assertIn("not", body.lower(), path)

    def test_ghost_posts_named_404_no_phantom_audit(self):
        for path, data in (
            ("/import/confirm/99999", {}),
            ("/import/batch/99999/reverse", {}),
            ("/sites/99999/close", {"closed_date": "2027-06-01"}),
            ("/inspections/99999/withdraw", {"reason": "x327"}),
            ("/observations/99999/withdraw", {"reason": "x327"}),
            ("/actions/99999/withdraw", {"reason": "x327"}),
            ("/incidents/99999/withdraw", {"reason": "x327"}),
            ("/incidents/99999/restore", {}),
        ):
            status, _h, body = self.c.post(path, data)
            self.assertTrue(status.startswith("404"), (path, status))
            self.assertIn("not found", body.lower(), path)
            self.assertIn("99999", body, path)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM audit_log WHERE entity_id='99999'"), [(0,)]
        )

    def test_huge_site_name_refused(self):
        status, _h, body = self.c.post("/sites", dict(SITE_ANSWERS, name="S" * 100004))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("300", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)])
        status, _h, _b = self.c.post("/sites", dict(SITE_ANSWERS, name="Yard327"))
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT name FROM sites"), [("Yard327",)])


if __name__ == "__main__":
    unittest.main()
