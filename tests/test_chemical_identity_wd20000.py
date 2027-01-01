"""Chemical identifier respelled with invisible character refused (wd20000).

Hand calculation first (today 2027-01-11): register "Solvent 20000"
at the site with no SDS file: present 1, SDS missing 1. Resubmitting
the same chemical as "Solvent<ZWSP>  20000" (zero-width space and a
double space) must be refused naming "Solvent 20000" and present
stays 1. A different product "Primer 20000" is accepted: present 2.
After removing "Solvent 20000" with a date and reason, re-registering
the respelled identifier is accepted because a removed chemical does
not block: present 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalIdentityWd20000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Chemical Site20000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def present(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM chemicals WHERE status='present'")[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def register(self, **over: str) -> tuple[str, str]:
        fields = {
            "site_id": "1",
            "product_identifier": "Solvent 20000",
            "manufacturer": "Maker20000",
            "hazard_wording": "Flammable20000",
            "work_area": "Store 20000",
            "quantity": "4",
            "unit": "drums",
            "sds_revision_date": "2026-11-01",
            "sds_accessible_at": "Store office20000",
        }
        fields.update(over)
        status, _h, body = self.c.post("/chemicals", fields)
        return str(status), str(body)

    def test_respelled_present_chemical_refused_counts_stand(self) -> None:
        status, _body = self.register()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.present(), 1)

        status, body = self.register(product_identifier="Solvent\u200b  20000")
        self.assertIn("Solvent 20000", body)
        self.assertIn("already present", body)
        self.assertEqual(self.present(), 1)

        status, _body = self.register(product_identifier="Primer 20000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.present(), 2)

        chem_pk = self.sql(
            "SELECT id FROM chemicals WHERE product_identifier='Solvent 20000'"
        )[0][0]
        self.post_ok(
            f"/chemicals/{chem_pk}/remove",
            {
                "removed_date": "2027-01-10",
                "reason": "used up20000",
            },
        )
        self.assertEqual(self.present(), 1)

        status, _body = self.register(product_identifier="Solvent\u200b  20000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.present(), 2)


if __name__ == "__main__":
    unittest.main()
