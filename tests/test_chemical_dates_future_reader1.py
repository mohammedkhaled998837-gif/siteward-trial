"""Chemical happened dates after today are refused (real workday).

Hand expectation, today pinned 2027-01-11: an SDS revision dated
2027-01-12 (tomorrow, the one-day typo) cannot have been revised
yet, so registering with it is refused naming the date and
nothing is stored; the same chemical with revision 2027-01-11
registers, present count exactly 1. Removing it dated
2027-01-12 is refused naming the date and it stays present;
removing it dated today records, present count exactly 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalDatesFutureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Chem Future Site",
                "street_address": "1 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def present(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT COUNT(*) FROM chemicals WHERE status='present'"
        ).fetchone()
        conn.close()
        return row[0]

    def register(self, revision):
        return self.c.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Solvent Future",
                "manufacturer": "Acme",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store A",
                "quantity": "20",
                "unit": "L",
                "sds_revision_date": revision,
                "sds_accessible_at": "Site office shelf",
            },
        )

    def test_future_revision_and_removal_refused(self):
        status, _h, body = self.register("2027-01-12")
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.present(), 0)

        status, _h, body = self.register("2027-01-11")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.present(), 1)

        status, _h, body = self.c.post(
            "/chemicals/1/remove",
            {"removed_date": "2027-01-12", "reason": "Used up"},
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.present(), 1)

        status, _h, body = self.c.post(
            "/chemicals/1/remove",
            {"removed_date": "2027-01-11", "reason": "Used up"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.present(), 0)
