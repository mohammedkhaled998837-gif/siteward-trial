"""SDS revision date typo corrected from the chemicals screen.

Hand first, today 2027-01-11: Paint2459, 10 L in Store A2459,
container expiry 2027-06-01. Its SDS revision date was typed
2026-12-05; the sheet itself is revised 2026-02-05. Correcting
that one date with a written reason must leave quantity 10 L and
expiry 2027-06-01 standing, name the old date and the reason in
the correction history, and carry 2026-02-05 in the inventory
CSV. A future revision date (2027-01-12) is refused and nothing
changes, the same refusal as registering it.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalSdsRevisionCorrectedWd2459Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2459",
                "opened_date": "2026-11-02",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def correct(self, revision: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/chemicals/1/correct",
            {
                "product_identifier": "Paint2459",
                "manufacturer": "Acme2459",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store A2459",
                "quantity": "10",
                "unit": "L",
                "sds_revision_date": revision,
                "sds_accessible_at": "Store office2459",
                "container_expiry_date": "2027-06-01",
                "reason": reason,
            },
        )
        return status, str(body)

    def test_revision_date_typo_corrected_old_named(self) -> None:
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Paint2459",
                "manufacturer": "Acme2459",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store A2459",
                "quantity": "10",
                "unit": "L",
                "sds_revision_date": "2026-12-05",
                "sds_accessible_at": "Store office2459",
                "container_expiry_date": "2027-06-01",
            },
        )

        status, body = self.correct("2027-01-12", "future check2459")
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("2027-01-12", body)

        status, body = self.correct("2026-02-05", "revision month typed wrong2459")
        self.assertTrue(status.startswith("303"), (status, body[-300:]))

        page = self.get_ok("/chemicals")
        self.assertIn("value='2026-02-05'", page)
        self.assertIn("10 L", page)
        self.assertIn("container expiry 2027-06-01", page)

        csv_body = self.get_ok("/chemicals.csv")
        self.assertIn("Paint2459", csv_body)
        self.assertIn("2026-02-05", csv_body)
        # wd2541: the old date now stands named in correction_note
        # history (old -> new with reason); the revision column
        # itself reads the corrected 2026-02-05 only.
        self.assertIn("sds_revision_date: 2026-12-05 -> 2026-02-05", csv_body)

        audit = self.get_ok("/corrections")
        self.assertIn("2026-12-05", audit)
        self.assertIn("2026-02-05", audit)
        self.assertIn("revision month typed wrong2459", audit)


if __name__ == "__main__":
    unittest.main()
