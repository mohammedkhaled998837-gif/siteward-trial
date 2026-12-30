"""Blank Companies period/site in the address refused by name.

Hand calc: today fixed 2027-04-15, site Alpha2714, company
Steel2714 with one worker. Absence opens current month (April
2027) at all sites and shows "Steel2714 workers:". A blank typed
start, end, or site (empty or space/tab only) must be refused
naming the blank field with no figures, never substituted with
the current month or all sites in silence. A named March 2027
period at Alpha, site=all, and Arabic-Indic site digits show
figures as before.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class CompaniesBlankTyped2714Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Own2714",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Rana",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Alpha2714", opened_date="2027-01-01")
        )
        self.alpha = self.sql("SELECT id FROM sites WHERE name='Alpha2714'")[0][0]
        self.c.post("/companies", {"name": "Steel2714", "kind": "subcontractor"})
        steel = self.sql("SELECT id FROM companies WHERE name='Steel2714'")[0][0]
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "employment_type,company_id) VALUES('S2714','Sam Steel',?,"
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

    def test_blank_period_or_site_refused_by_name_no_figures(self) -> None:
        cases = (
            ("start=&end=2027-03-31", "start"),
            ("start=2027-03-01&end=", "end"),
            ("start=%20&end=2027-03-31", "start"),
            ("start=2027-03-01&end=%09", "end"),
            ("start=2027-03-01&end=2027-03-31&site=", "site"),
            ("start=2027-03-01&end=2027-03-31&site=%20", "site"),
        )
        for query, field in cases:
            body = self.page(query)
            self.assertIn(f"blank {field}", body, query)
            self.assertNotIn("Steel2714 workers:", body, query)

    def test_absent_and_named_show_figures(self) -> None:
        body = self.page("")
        self.assertIn("Steel2714 workers:", body)
        self.assertIn("2027-04-01 to 2027-04-15", body)
        body = self.page(f"start=2027-03-01&end=2027-03-31&site={self.alpha}")
        self.assertIn("Steel2714 workers:", body)
        body = self.page("start=2027-03-01&end=2027-03-31&site=all")
        self.assertIn("Steel2714 workers:", body)
        arabic = "".join(chr(0x660 + int(d)) for d in str(self.alpha))
        body = self.page(f"start=2027-03-01&end=2027-03-31&site={arabic}")
        self.assertIn("Steel2714 workers:", body)


if __name__ == "__main__":
    unittest.main()
