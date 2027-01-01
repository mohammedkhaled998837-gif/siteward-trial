"""Present chemicals with no SDS named on Today.

Hand expectation, written before running. Today 2027-01-11.
- Solvent2350 present, no SDS file -> named on Today.
- Glue2350 present, no SDS file -> named on Today.
- Paint2350 present with SDS file -> absent from the card.
Reopening keeps both; attaching Solvent2350's SDS clears only
it; removing Glue2350 as used up clears the card.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SDS = b"%PDF-1.4 fake sds bytes2350"


class SdsMissingMorningWd2350Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha",
                "opened_date": "2026-11-02",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, _h, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, product, with_sds=False):
        files = {"sds_file": (f"{product}-sds.pdf", SDS)} if with_sds else None
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": product,
                "manufacturer": "Acme2350",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store A",
                "quantity": "10",
                "unit": "L",
                "sds_revision_date": "2026-01-15" if with_sds else "",
                "sds_accessible_at": "Site office shelf" if with_sds else "",
            },
            files=files,
        )

    def today(self):
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_sds_missing_named_on_today_until_closed(self):
        self.add("Solvent2350")
        self.add("Glue2350")
        self.add("Paint2350", with_sds=True)

        body = self.today()
        self.assertIn("Chemicals with no SDS on file", body)
        self.assertIn("Solvent2350", body)
        self.assertIn("Glue2350", body)
        self.assertIn("Alpha", body)
        self.assertNotIn("Paint2350", body)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("Solvent2350", self.today())

        self.post_ok(
            "/chemicals/1/sds",
            {"sds_revision_date": "2026-01-15"},
            files={"sds_file": ("solvent2350-sds.pdf", SDS)},
        )
        body = self.today()
        self.assertNotIn("Solvent2350", body)
        self.assertIn("Glue2350", body)

        self.post_ok(
            "/chemicals/2/remove",
            {"removed_date": "2027-01-11", "reason": "Used up2350"},
        )
        body = self.today()
        self.assertNotIn("Glue2350", body)


if __name__ == "__main__":
    unittest.main()
