"""Chemical correction history named on screen and CSV.

Hand: today 2027-01-11. Solvant2541 by Acmee2541, 20 litres,
container expiry 2027-01-12 (tomorrow), present. The SDS says
Solvent2541 by Acme2541. Correcting both spellings with a
reason must name old -> new and the reason on the chemicals
screen and in /chemicals.csv correction_note, expiry and
present standing. A second correction (work area Store A2541
-> Store B2541) must keep the first named. Blank identifier
and no reason are refused, nothing stored.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalCorrectionHistoryWd2541Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Chem Site2541",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def fields(self, **over: str) -> dict[str, str]:
        base = {
            "product_identifier": "Solvent2541",
            "manufacturer": "Acme2541",
            "hazard_wording": "Flammable2541",
            "work_area": "Store A2541",
            "quantity": "20",
            "unit": "litres",
            "sds_revision_date": "",
            "sds_accessible_at": "",
            "container_expiry_date": "2027-01-12",
            "reason": "spelling copied from the SDS2541",
        }
        base.update(over)
        return base

    def test_correction_history_screen_and_csv(self) -> None:
        self.post(
            "/chemicals",
            {
                "site_id": "1",
                **self.fields(
                    product_identifier="Solvant2541", manufacturer="Acmee2541"
                ),
            },
        )
        conn = sqlite3.connect(self.db)
        chem_id = conn.execute("SELECT id FROM chemicals").fetchone()[0]
        conn.close()
        # Refusals first: blank identifier, no reason.
        for bad in ({"product_identifier": ""}, {"reason": ""}):
            status, _h, body = self.c.post(
                f"/chemicals/{chem_id}/correct", self.fields(**bad)
            )
            self.assertTrue(status.startswith("400"), (bad, status))
            self.assertIn("Nothing was saved", str(body))
        self.post(f"/chemicals/{chem_id}/correct", self.fields())
        self.post(
            f"/chemicals/{chem_id}/correct",
            self.fields(work_area="Store B2541", reason="moved to Store B2541"),
        )
        screen = self.get("/chemicals")
        self.assertIn("Solvant2541", screen)
        self.assertIn("Acmee2541", screen)
        self.assertIn("spelling copied from the SDS2541", screen)
        self.assertIn("Store A2541", screen)
        self.assertIn("2027-01-12", screen)
        rows = list(csv.DictReader(io.StringIO(self.get("/chemicals.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["product_identifier"], "Solvent2541")
        self.assertEqual(row["container_expiry_date"], "2027-01-12")
        self.assertEqual(row["status"], "present")
        note = row["correction_note"]
        self.assertIn("Solvant2541", note)
        self.assertIn("Acmee2541", note)
        self.assertIn("spelling copied from the SDS2541", note)
        self.assertIn("Store A2541", note)
        self.assertIn("moved to Store B2541", note)
