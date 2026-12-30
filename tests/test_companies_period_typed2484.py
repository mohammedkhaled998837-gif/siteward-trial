"""Companies period/site typed values refused by name, never substituted.

Hand calc: site Alpha2484, company Steel2484 with one worker.
Valid March 2027 period at Alpha shows "Steel2484 workers:" figures.
A typed bad start, a reversed period, or a typed site that is not an
existing site number shows no company figures and names the typed
value(s) instead of silently showing the current month / all sites.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class CompaniesPeriodTyped2484Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Own2484",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Rana",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Alpha2484", opened_date="2027-01-01")
        )
        self.alpha = self.sql("SELECT id FROM sites WHERE name='Alpha2484'")[0][0]
        self.c.post("/companies", {"name": "Steel2484", "kind": "subcontractor"})
        steel = self.sql("SELECT id FROM companies WHERE name='Steel2484'")[0][0]
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "employment_type,company_id) VALUES('S2484','Sam Steel',?,"
            "'subcontractor',?)",
            (self.alpha, steel),
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple[object, ...] = ()) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def page(self, query: str) -> str:
        status, _h, body = self.c.request("GET", f"/companies?{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_valid_period_and_site_show_figures(self) -> None:
        body = self.page(f"start=2027-03-01&end=2027-03-31&site={self.alpha}")
        self.assertIn("Steel2484 workers:", body)

    def test_bad_period_refused_by_name_no_figures(self) -> None:
        body = self.page("start=2027-13-01&end=2027-03-31")
        self.assertIn("2027-13-01", body)
        self.assertNotIn("Steel2484 workers:", body)
        body = self.page("start=2027-03-31&end=2027-03-01")
        self.assertIn("2027-03-31", body)
        self.assertIn("2027-03-01", body)
        self.assertNotIn("Steel2484 workers:", body)

    def test_bad_site_refused_by_name_no_figures(self) -> None:
        for typed in ("abc", "99999", "%2B1", "1_0"):
            body = self.page(f"start=2027-03-01&end=2027-03-31&site={typed}")
            self.assertNotIn("Steel2484 workers:", body, typed)
        body = self.page("start=2027-03-01&end=2027-03-31&site=abc")
        self.assertIn("abc", body)


if __name__ == "__main__":
    unittest.main()
