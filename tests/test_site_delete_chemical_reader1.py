"""Deleting a site that still carries a chemical record.

Hand expectation: one site and one chemical recorded at it.
Deleting the site is refused by name ("1 record(s) attached"),
with no 500 page, and both the site and the chemical remain.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteDeleteChemicalReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Delete Guard Reader1",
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
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "GuardedReader1",
                "manufacturer": "Acme",
                "hazard_wording": "Flammable",
                "work_area": "Store A",
                "quantity": "1",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_site_with_chemical_is_not_deleted(self) -> None:
        status, _h, body = self.c.post("/sites/1/delete", {})
        self.assertFalse(status.startswith("500"), (status, body[-300:]))
        self.assertIn("1 record(s)", body)
        self.assertIn("cannot be deleted", body)
        conn = sqlite3.connect(self.db)
        sites = conn.execute("SELECT id, name FROM sites").fetchall()
        chemicals = conn.execute(
            "SELECT site_id, product_identifier FROM chemicals"
        ).fetchall()
        conn.close()
        self.assertEqual(sites, [(1, "Delete Guard Reader1")])
        self.assertEqual(chemicals, [(1, "GuardedReader1")])


if __name__ == "__main__":
    unittest.main()
