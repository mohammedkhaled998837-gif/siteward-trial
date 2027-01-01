"""Visitor still signed in past expected departure named on Today.

Hand expectation, written before running. Today 2027-01-11.
- V-2372 Sara2372 entered Alpha Yard2372 2027-01-10 09:00, expected
  departure 2027-01-10 16:00, never signed out: 1 day past her
  expected departure date on 2027-01-11.
- V2-2372 Omar2372 entered 2027-01-11 07:00, expected departure
  2027-01-11 16:00: not past it.
- V3-2372 Lina2372 entered 2027-01-10 09:00, expected 2027-01-10
  16:00, signed out 2027-01-10 15:00.
Today must name Sara2372 with site, host and expected departure
until sign-out is recorded from her entry screen; reopening the
app keeps her; Omar2372 and Lina2372 never appear. Signing Sara
out at 2027-01-11 08:00 clears only her.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorMorningWd2372Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2372",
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

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def enter(self, entry_id: str, person: str, entry_at: str, expected: str) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": "1",
                "person_name": person,
                "kind": "visitor",
                "company": "Acme2372",
                "host": "Host2372",
                "purpose": "Delivery2372",
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Gate2372",
                "notes": "",
            },
        )

    def test_visitor_past_expected_departure_named_until_signed_out(self) -> None:
        self.enter("V-2372", "Sara2372", "2027-01-10 09:00", "2027-01-10 16:00")
        self.enter("V2-2372", "Omar2372", "2027-01-11 07:00", "2027-01-11 16:00")
        self.enter("V3-2372", "Lina2372", "2027-01-10 09:00", "2027-01-10 16:00")
        # Lina (entry 3) signs out the same day.
        self.post_ok(
            "/visitors/3",
            {
                "form": "sign_out",
                "departed_at": "2027-01-10 15:00",
                "actor": "Gate2372",
            },
        )

        # The visitors screen itself counts Sara still on site.
        status, _h, body = self.c.request("GET", "/visitors")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Sara2372", body)

        home = self.today()
        self.assertIn("Visitors still signed in", home)
        self.assertIn("Sara2372", home)
        self.assertIn("Alpha Yard2372", home)
        self.assertIn("Host2372", home)
        self.assertIn("2027-01-10 16:00", home)
        self.assertIn("1 day past expected departure", home)
        self.assertNotIn("Omar2372", home)
        self.assertNotIn("Lina2372", home)

        # Reopening the app keeps her named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        home = self.today()
        self.assertIn("Sara2372", home)
        self.assertNotIn("Omar2372", home)

        # Signing Sara out clears only her.
        self.post_ok(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 08:00",
                "actor": "Gate2372",
            },
        )
        home = self.today()
        self.assertNotIn("Sara2372", home)
        self.assertNotIn("Omar2372", home)
        self.assertNotIn("Lina2372", home)
