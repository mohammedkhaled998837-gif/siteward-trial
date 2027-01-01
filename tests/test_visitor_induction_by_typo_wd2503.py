"""Visitor induction confirmer typo corrected, departure stands.

Hand expectation, written before running. Today 2027-01-11.
- V-2503 Sara2503 entered Alpha Yard2503 2027-01-10 09:00,
  expected departure 2027-01-10 16:00, host Host2503, induction
  confirmed by written "Dnia2503", signed out 2027-01-10 15:00:
  departed, 6 hours on site.
- Next morning the confirmer spelling is corrected to "Dina2503"
  with a written reason. She must stay departed at 15:00, stay
  off Today, and the old spelling and reason stay named on her
  entry; the CSV carries the corrected confirmer, the same
  departed time, and the correction note.
- Blank confirmer and a correction with no reason are refused
  and change nothing. An old form without the field keeps the
  recorded confirmer.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorInductionByTypoWd2503Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2503",
                "opened_date": "2026-12-01",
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

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def test_induction_confirmer_typo_corrected_departure_stands(self) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": "V-2503",
                "site_id": "1",
                "person_name": "Sara2503",
                "kind": "visitor",
                "company": "Acme2503",
                "host": "Host2503",
                "purpose": "Delivery2503",
                "entry_at": "2027-01-10 09:00",
                "expected_departure": "2027-01-10 16:00",
                "induction_confirmed": "yes",
                "induction_by": "Dnia2503",
                "notes": "",
            },
        )
        self.post_ok(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-10 15:00",
                "actor": "Gate2503",
            },
        )
        detail = self.get("/visitors/1")
        self.assertIn("departed", detail)
        self.assertIn("name='induction_by'", detail)
        self.assertIn("Dnia2503", detail)

        base = {
            "form": "correct",
            "host": "Host2503",
            "expected_departure": "2027-01-10 16:00",
            "actor": "Gate2503",
            "event_date": "2027-01-11",
        }
        # Blank confirmer: refused by name, nothing changes.
        body = self.post_ok(
            "/visitors/1",
            {**base, "induction_by": "", "reason": "confirmer spelling2503"},
        )
        self.assertIn("induction_by is empty", body)
        self.assertIn("Induction confirmed by Dnia2503", self.get("/visitors/1"))

        # No reason: refused, nothing changes.
        body = self.post_ok(
            "/visitors/1", {**base, "induction_by": "Dina2503", "reason": ""}
        )
        self.assertIn("reason", body.lower())
        self.assertIn("Induction confirmed by Dnia2503", self.get("/visitors/1"))

        self.post_ok(
            "/visitors/1",
            {**base, "induction_by": "Dina2503", "reason": "confirmer spelling2503"},
        )
        detail = self.get("/visitors/1")
        self.assertIn("Induction confirmed by Dina2503", detail)
        self.assertIn("induction_by Dnia2503 -&gt; Dina2503", detail)
        self.assertIn("confirmer spelling2503", detail)
        self.assertIn("out: 2027-01-10 15:00", detail)
        self.assertIn("departed", detail)
        self.assertNotIn("Sara2503", self.get("/"))

        csv_body = self.get("/visitors.csv")
        self.assertIn("Dina2503", csv_body)
        self.assertIn("2027-01-10 15:00", csv_body)
        self.assertIn("departed", csv_body)
        self.assertIn("Dnia2503", csv_body)
        self.assertIn("confirmer spelling2503", csv_body)

        # An old form without the field keeps the recorded confirmer.
        self.post_ok(
            "/visitors/1",
            {**base, "host": "Host2503", "reason": "host checked2503"},
        )
        self.assertIn("Induction confirmed by Dina2503", self.get("/visitors/1"))
