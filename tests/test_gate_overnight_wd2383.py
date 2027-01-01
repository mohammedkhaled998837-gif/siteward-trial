"""Gate entry still inside overnight named on Today.

Hand expectation, written before running. Today 2027-01-11.
- G-2383 Sara2383 entered Alpha Yard2383 2027-01-10 09:00,
  expected departure 2027-01-12 16:00, never signed out: still
  inside overnight on the morning of 2027-01-11.
- G2-2383 Omar2383 entered 2027-01-11 07:00, expected departure
  2027-01-11 16:00: entered today, not overnight.
- G3-2383 Lina2383 entered 2027-01-10 09:00, signed out
  2027-01-10 15:00.
Today must name Sara2383 with site, host and entry time until
sign-out is recorded from her entry screen; reopening the app
keeps her; Omar2383 and Lina2383 never appear. Signing Sara out
at 2027-01-11 08:00 clears only her.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GateOvernightWd2383Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2383",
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
                "kind": "contractor",
                "company": "Acme2383",
                "host": "Host2383",
                "purpose": "Work2383",
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Gate2383",
                "notes": "",
            },
        )

    def test_overnight_entry_named_until_signed_out(self) -> None:
        self.enter("G-2383", "Sara2383", "2027-01-10 09:00", "2027-01-12 16:00")
        self.enter("G2-2383", "Omar2383", "2027-01-11 07:00", "2027-01-11 16:00")
        self.enter("G3-2383", "Lina2383", "2027-01-10 09:00", "2027-01-10 16:00")
        self.post_ok(
            "/visitors/3",
            {
                "form": "sign_out",
                "departed_at": "2027-01-10 15:00",
                "actor": "Gate2383",
            },
        )

        status, _h, body = self.c.request("GET", "/visitors")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Sara2383", body)

        home = self.today()
        self.assertIn("Visitors still signed in", home)
        self.assertIn("Sara2383", home)
        self.assertIn("Alpha Yard2383", home)
        self.assertIn("Host2383", home)
        self.assertIn("2027-01-10 09:00", home)
        self.assertIn("still signed in overnight", home)
        self.assertNotIn("Omar2383", home)
        self.assertNotIn("Lina2383", home)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        home = self.today()
        self.assertIn("Sara2383", home)
        self.assertNotIn("Omar2383", home)

        self.post_ok(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 08:00",
                "actor": "Gate2383",
            },
        )
        home = self.today()
        self.assertNotIn("Sara2383", home)
        self.assertNotIn("Omar2383", home)
        self.assertNotIn("Lina2383", home)
