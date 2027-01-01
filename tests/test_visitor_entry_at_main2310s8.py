"""Mistyped visitor entry time correctable on its screen.

Hand expectation, written before running. Today 2027-01-11, site
opened 2026-12-01.
- V-2310S8B Nadia2310S8 in 2027-01-10 07:00, expected 08:00,
  out 08:15.
- V-2310S8 Nadia2310S8 typed in 09:30 (really 08:30), expected
  16:00, out 15:00: typed stay 5.5 h, real stay 6.5 h. As-of
  2027-01-10 09:00: typed on site 0, departed 1; corrected
  on site 1, overdue 0, departed 1.
- Correcting entry_at to 08:30 stands, old -> new named on the
  detail and in the CSV, departure 15:00 stands.
- Refused, nothing stored: blank entry_at; 2026-11-30 08:30
  (before the site opened); future 2027-01-12 08:30; 16:00 (not
  before expected departure); 15:30 (after departure 15:00);
  08:00 (overlaps V-2310S8B, named); identical resubmission.
- An old form without entry_at keeps the recorded entry time.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorEntryAtMain2310s8Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2310S8",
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

    def enter(self, entry_id: str, entry_at: str, expected: str) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": "1",
                "person_name": "Nadia2310S8",
                "kind": "visitor",
                "company": "Acme2310S8",
                "host": "Host2310S8",
                "purpose": "Delivery2310S8",
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Dina2310S8",
                "notes": "",
            },
        )

    def test_entry_time_corrected_departure_stands(self) -> None:
        self.enter("V-2310S8B", "2027-01-10 07:00", "2027-01-10 08:00")
        self.post_ok(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-10 08:15",
                "actor": "Gate2310S8",
            },
        )
        self.enter("V-2310S8", "2027-01-10 09:30", "2027-01-10 16:00")
        self.post_ok(
            "/visitors/2",
            {
                "form": "sign_out",
                "departed_at": "2027-01-10 15:00",
                "actor": "Gate2310S8",
            },
        )
        check = self.post_ok(
            "/visitors", {"form": "check", "as_of": "2027-01-10 09:00"}
        )
        self.assertIn("on site: 0", check)
        self.assertIn("departed: 1", check)
        detail = self.get("/visitors/2")
        self.assertIn("name='entry_at'", detail)
        self.assertIn("2027-01-10 09:30", detail)

        base = {
            "form": "correct",
            "host": "Host2310S8",
            "expected_departure": "2027-01-10 16:00",
            "induction_by": "Dina2310S8",
            "reason": "gate log checked2310S8",
            "actor": "Gate2310S8",
            "event_date": "2027-01-11",
        }
        refused = [
            ("", "entry_at is empty"),
            ("2026-11-30 08:30", "2026-12-01"),
            ("2027-01-12 08:30", "2027-01-12"),
            ("2027-01-10 16:00", "expected_departure"),
            ("2027-01-10 15:30", "2027-01-10 15:00"),
            ("2027-01-10 08:00", "V-2310S8B"),
        ]
        for entry_at, named in refused:
            body = self.post_ok("/visitors/2", {**base, "entry_at": entry_at})
            self.assertIn(named, body, entry_at)
            self.assertIn("In: 2027-01-10 09:30", self.get("/visitors/2"))

        self.post_ok("/visitors/2", {**base, "entry_at": "2027-01-10 08:30"})
        detail = self.get("/visitors/2")
        self.assertIn("In: 2027-01-10 08:30", detail)
        self.assertIn("entry_at 2027-01-10 09:30 -&gt; 2027-01-10 08:30", detail)
        self.assertIn("gate log checked2310S8", detail)
        self.assertIn("out: 2027-01-10 15:00", detail)
        self.assertIn("departed", detail)
        check = self.post_ok(
            "/visitors", {"form": "check", "as_of": "2027-01-10 09:00"}
        )
        self.assertIn("on site: 1", check)
        self.assertIn("overdue on site: 0", check)
        self.assertIn("departed: 1", check)

        csv_body = self.get("/visitors.csv")
        self.assertIn("2027-01-10 08:30", csv_body)
        self.assertIn("2027-01-10 09:30", csv_body)

        # Identical correction resubmitted: refused, no new history.
        body = self.post_ok("/visitors/2", {**base, "entry_at": "2027-01-10 08:30"})
        self.assertIn("nothing changed", body)
        self.assertEqual(self.get("/visitors/2").count("entry_at 2027-01-10 09:30"), 1)

        # An old form without entry_at keeps the recorded entry time.
        self.post_ok("/visitors/2", {**base, "host": "Host2310S8B"})
        detail = self.get("/visitors/2")
        self.assertIn("In: 2027-01-10 08:30", detail)
        self.assertIn("Host: Host2310S8B", detail)
