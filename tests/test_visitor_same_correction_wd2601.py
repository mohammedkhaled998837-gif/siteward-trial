"""Visitor correction resubmitted with recorded values refused.

Hand expectation, written before running. Today 2027-01-11.
- V-2601 Sara2601 entered Alpha Yard2601 2027-01-10 09:00,
  expected departure 2027-01-10 16:00, host Host2601, induction
  confirmed by Dina2601, signed out 2027-01-10 15:00: departed,
  6 hours on site, off Today.
- Sending the correction form with the recorded values unchanged
  changes nothing: refused by name, nothing stored.
- Correcting host Host2601 -> Host Lead2601 with a written reason
  keeps departed 15:00 and writes one correction in history/CSV.
- Resending that same correction form is refused the same way;
  history still names exactly one correction, no "no change".
- Blank reason refused, nothing stored.
- Correcting only the induction confirmer (host and expected
  departure already standing) is a real correction and is
  accepted: Dina2601 -> Dina Adel2601, second history line.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorSameCorrectionWd2601Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2601",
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

    def test_same_correction_refused_history_stands(self) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": "V-2601",
                "site_id": "1",
                "person_name": "Sara2601",
                "kind": "visitor",
                "company": "Acme2601",
                "host": "Host2601",
                "purpose": "Delivery2601",
                "entry_at": "2027-01-10 09:00",
                "expected_departure": "2027-01-10 16:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina2601",
                "notes": "",
            },
        )
        self.post_ok(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-10 15:00",
                "actor": "Gate2601",
            },
        )
        detail = self.get("/visitors/1")
        self.assertIn("departed", detail)
        self.assertNotIn("Sara2601", self.get("/"))

        recorded = {
            "form": "correct",
            "host": "Host2601",
            "expected_departure": "2027-01-10 16:00",
            "induction_by": "Dina2601",
            "actor": "Gate2601",
            "event_date": "2027-01-11",
            "reason": "host checked2601",
        }
        # Recorded values unchanged: refused by name, nothing stored.
        body = self.post_ok("/visitors/1", recorded)
        self.assertIn("already stands", body)
        detail = self.get("/visitors/1")
        self.assertNotIn("no change", detail)
        self.assertNotIn("host checked2601", detail)

        # Blank reason: refused, nothing stored.
        body = self.post_ok(
            "/visitors/1", {**recorded, "host": "Host Lead2601", "reason": ""}
        )
        self.assertIn("reason", body.lower())
        self.assertNotIn("Host Lead2601", self.get("/visitors/1"))

        # Real correction: one history line, departure stands.
        corrected = {**recorded, "host": "Host Lead2601", "reason": "host title2601"}
        self.post_ok("/visitors/1", corrected)
        detail = self.get("/visitors/1")
        self.assertIn("host Host2601 -&gt; Host Lead2601", detail)
        self.assertIn("host title2601", detail)
        self.assertIn("out: 2027-01-10 15:00", detail)
        self.assertIn("departed", detail)
        self.assertEqual(detail.count("host title2601"), 1)

        # Resending the same correction: refused, history unchanged.
        body = self.post_ok("/visitors/1", corrected)
        self.assertIn("already stands", body)
        detail = self.get("/visitors/1")
        self.assertEqual(detail.count("host title2601"), 1)
        self.assertNotIn("no change", detail)
        self.assertIn("out: 2027-01-10 15:00", detail)
        self.assertNotIn("Sara2601", self.get("/"))

        # Induction-only correction: host/expected already stand,
        # confirmer changes, so it must be accepted.
        self.post_ok(
            "/visitors/1",
            {
                **corrected,
                "induction_by": "Dina Adel2601",
                "reason": "confirmer name2601",
            },
        )
        detail = self.get("/visitors/1")
        self.assertIn("Induction confirmed by Dina Adel2601", detail)
        self.assertIn("induction_by Dina2601 -&gt; Dina Adel2601", detail)
        self.assertEqual(detail.count("confirmer name2601"), 1)
        self.assertEqual(detail.count("host title2601"), 1)
        self.assertIn("out: 2027-01-10 15:00", detail)

        csv_body = self.get("/visitors.csv")
        self.assertIn("Host Lead2601", csv_body)
        self.assertIn("2027-01-10 15:00", csv_body)
        self.assertIn("departed", csv_body)
        self.assertEqual(csv_body.count("host title2601"), 1)
        self.assertNotIn("no change", csv_body)
