"""Companies typed period/site control characters refused by name.

Hand calc: site Alpha2570, company Steel2570 with one worker.
Clean March 2027 period at Alpha shows "Steel2570 workers:".
A whitespace control character (VT, FF, NEL) around the typed site
number must not be trimmed away into site Alpha's figures, and one
in a typed period date must be named by its code; either way no
company figures are shown. Arabic-Indic site digits, tab/space
around the site number, and site=all still show figures.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class CompaniesTypedControlChars2570Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Own2570",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Rana",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Alpha2570", opened_date="2027-01-01")
        )
        self.alpha = self.sql("SELECT id FROM sites WHERE name='Alpha2570'")[0][0]
        self.c.post("/companies", {"name": "Steel2570", "kind": "subcontractor"})
        steel = self.sql("SELECT id FROM companies WHERE name='Steel2570'")[0][0]
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "employment_type,company_id) VALUES('S2570','Sam Steel',?,"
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

    def test_poisoned_site_refused_by_name_no_figures(self) -> None:
        period = "start=2027-03-01&end=2027-03-31"
        for typed, code in (
            (f"%0B{self.alpha}", "U+000B"),
            (f"{self.alpha}%0C", "U+000C"),
            (f"%C2%85{self.alpha}", "U+0085"),
        ):
            body = self.page(f"{period}&site={typed}")
            self.assertIn("site", body, typed)
            self.assertIn(code, body, typed)
            self.assertNotIn("Steel2570 workers:", body, typed)

    def test_poisoned_period_refused_by_name_no_figures(self) -> None:
        body = self.page(f"start=%0B2027-03-01&end=2027-03-31&site={self.alpha}")
        self.assertIn("start", body)
        self.assertIn("U+000B", body)
        self.assertNotIn("Steel2570 workers:", body)
        body = self.page(f"start=2027-03-01&end=2027-03-31%0C&site={self.alpha}")
        self.assertIn("end", body)
        self.assertIn("U+000C", body)
        self.assertNotIn("Steel2570 workers:", body)

    def test_clean_typed_values_show_figures(self) -> None:
        period = "start=2027-03-01&end=2027-03-31"
        arabic = str(self.alpha).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        from urllib.parse import quote

        for typed in (str(self.alpha), quote(arabic), f"%09{self.alpha}%20", "all"):
            body = self.page(f"{period}&site={typed}")
            self.assertIn("Steel2570 workers:", body, typed)
        body = self.page(period)
        self.assertIn("Steel2570 workers:", body)


if __name__ == "__main__":
    unittest.main()
