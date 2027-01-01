"""Visitor host typo corrected after sign-out, departure stands.

Hand expectation, written before running. Today 2027-01-11.
- V-2442 Sara2442 entered Alpha Yard2442 2027-01-10 09:00,
  expected departure 2027-01-10 16:00, host written "Hots2442",
  signed out 2027-01-10 15:00: departed, 6 hours on site.
- Next morning the host spelling is corrected to "Host2442" with
  a written reason. She must stay departed at 15:00 (never put
  back on site to fix a spelling), stay off Today, and the old
  spelling and reason stay named on her entry; the CSV carries
  the corrected host with the same departed time.
- A correction with no reason is refused and changes nothing.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorHostAfterDepartureWd2442Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2442",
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

    def test_host_typo_corrected_after_sign_out_departure_stands(self) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": "V-2442",
                "site_id": "1",
                "person_name": "Sara2442",
                "kind": "visitor",
                "company": "Acme2442",
                "host": "Hots2442",
                "purpose": "Delivery2442",
                "entry_at": "2027-01-10 09:00",
                "expected_departure": "2027-01-10 16:00",
                "induction_confirmed": "yes",
                "induction_by": "Gate2442",
                "notes": "",
            },
        )
        self.post_ok(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-10 15:00",
                "actor": "Gate2442",
            },
        )
        detail = self.get("/visitors/1")
        self.assertIn("departed", detail)
        # Heading grew with the name (215e3fd5) and kind/company
        # (8bf3be89) corrections on the same form.
        self.assertIn(
            "Correct name / kind / company / host / expected departure / entry time",
            detail,
        )

        # No reason: refused, nothing changes.
        body = self.post_ok(
            "/visitors/1",
            {
                "form": "correct",
                "host": "Host2442",
                "expected_departure": "2027-01-10 16:00",
                "reason": "",
                "actor": "Gate2442",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("reason", body.lower())
        self.assertIn("Hots2442", self.get("/visitors/1"))

        self.post_ok(
            "/visitors/1",
            {
                "form": "correct",
                "host": "Host2442",
                "expected_departure": "2027-01-10 16:00",
                "reason": "host name spelling2442",
                "actor": "Gate2442",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get("/visitors/1")
        self.assertIn("Host: Host2442", detail)
        self.assertIn("Hots2442 -&gt; Host2442", detail)
        self.assertIn("host name spelling2442", detail)
        self.assertIn("out: 2027-01-10 15:00", detail)
        self.assertIn("departed", detail)
        self.assertNotIn("Sara2442", self.get("/"))

        csv_body = self.get("/visitors.csv")
        self.assertIn("Host2442", csv_body)
        self.assertIn("2027-01-10 15:00", csv_body)
        self.assertIn("departed", csv_body)

        # Reopening the app keeps the correction and the departure.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        detail = self.get("/visitors/1")
        self.assertIn("Host: Host2442", detail)
        self.assertIn("out: 2027-01-10 15:00", detail)
