"""Chemical correction with recorded values refused.

Hand: today 2027-01-11. Solvant3400 by Acme3400, 20 litres in
Store A3400, container expiry 2027-01-12 (tomorrow), present.
Resubmitting the correction form with every recorded value must
be refused by name and write no correction history. A real
spelling correction Solvant3400 -> Solvent3400 writes one
history line; resubmitting that form is refused again and the
history, expiry and present state stand.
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


class ChemicalSameCorrectionWd3400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Chem Site3400",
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
            "product_identifier": "Solvant3400",
            "manufacturer": "Acme3400",
            "hazard_wording": "Flammable3400",
            "work_area": "Store A3400",
            "quantity": "20",
            "unit": "litres",
            "sds_revision_date": "2026-12-01",
            "sds_accessible_at": "Store office3400",
            "container_expiry_date": "2027-01-12",
            "reason": "checked against the SDS3400",
        }
        base.update(over)
        return base

    def corrected_events(self) -> int:
        conn = sqlite3.connect(self.db)
        count = conn.execute(
            "SELECT COUNT(*) FROM audit_log"
            " WHERE entity='chemical' AND event='corrected'"
        ).fetchone()[0]
        conn.close()
        return int(count)

    def test_recorded_values_refused_real_correction_stands(self) -> None:
        self.post("/chemicals", {"site_id": "1", **self.fields()})
        conn = sqlite3.connect(self.db)
        chem_id = conn.execute("SELECT id FROM chemicals").fetchone()[0]
        conn.close()
        # Identical form: refused by name, no history written.
        status, _h, body = self.c.post(f"/chemicals/{chem_id}/correct", self.fields())
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("Solvant3400", str(body))
        self.assertIn("already stands with these values", str(body))
        self.assertIn("Nothing was saved", str(body))
        self.assertEqual(self.corrected_events(), 0)
        # Real spelling correction writes exactly one history line.
        self.post(
            f"/chemicals/{chem_id}/correct",
            self.fields(
                product_identifier="Solvent3400",
                reason="spelling copied from the SDS3400",
            ),
        )
        self.assertEqual(self.corrected_events(), 1)
        # Resubmitting the now-recorded values is refused again.
        status, _h, body = self.c.post(
            f"/chemicals/{chem_id}/correct",
            self.fields(
                product_identifier="Solvent3400",
                quantity="20.0",
                reason="spelling copied from the SDS3400",
            ),
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("already stands with these values", str(body))
        self.assertEqual(self.corrected_events(), 1)
        rows = list(csv.DictReader(io.StringIO(self.get("/chemicals.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["product_identifier"], "Solvent3400")
        self.assertEqual(row["container_expiry_date"], "2027-01-12")
        self.assertEqual(row["status"], "present")
        self.assertIn("Solvant3400", row["correction_note"])
        self.assertNotIn("no field changed", row["correction_note"])
