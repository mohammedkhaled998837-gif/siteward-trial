"""Huge written site id on the chemicals screen.

Hand expectation: site 1 exists. "0"*5000 + "1" is the number 1
(padding, not size), so the chemical registers at site 1.
"9"*5000 and the superscript "²" name no site: refused by name
("choose a site that exists"), nothing saved, no 500 page.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalHugeSiteIdReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Chem Site Reader1",
                "street_address": "1 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def _post(self, site_id, product):
        return self.c.post(
            "/chemicals",
            {
                "site_id": site_id,
                "product_identifier": product,
                "manufacturer": "Acme",
                "hazard_wording": "Flammable",
                "work_area": "Store A",
                "quantity": "1",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
            },
        )

    def test_huge_written_site_id(self):
        status, _h, body = self._post("0" * 5000 + "1", "PaddedReader1")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        for bad in ("9" * 5000, "²"):
            status, _h, body = self._post(bad, "RefusedReader1")
            self.assertTrue(status.startswith("400"), (status, body[-300:]))
            self.assertIn("choose a site that exists", body)
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT site_id, product_identifier FROM chemicals"
        ).fetchall()
        conn.close()
        self.assertEqual(rows, [(1, "PaddedReader1")])


if __name__ == "__main__":
    unittest.main()
