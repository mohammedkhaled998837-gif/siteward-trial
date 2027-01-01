"""Visitor entry/sign-out tomorrow refused (real day).

Hand expectation, today pinned 2027-01-11: an entry at
2027-01-12 08:00 (tomorrow, the one-day typo) cannot have
happened, so it is refused naming the date and entries stay
exactly 0; expected departure tomorrow is planned and stays
free. Entry today 2027-01-11 08:00 with expected departure
2027-01-12 records exactly 1. Sign-out tomorrow 2027-01-12
09:00 is refused naming the date and the visitor stays on
site; sign-out today 2027-01-11 09:00 records departed.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

CREATE = {
    "entry_id": "V-FUT",
    "site_id": "1",
    "person_name": "Amal",
    "kind": "visitor",
    "company": "Acme",
    "host": "Host",
    "purpose": "delivery",
    "induction_confirmed": "yes",
    "induction_by": "Inductor",
    "notes": "",
}


class VisitorEntryMomentsFutureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Visitor Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def rows(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT entry_at, departed_at FROM visitor_entries"
        ).fetchall()
        conn.close()
        return rows

    def test_future_moments_refused(self):
        _s, _h, body = self.c.post(
            "/visitors",
            {
                **CREATE,
                "entry_at": "2027-01-12 08:00",
                "expected_departure": "2027-01-12 17:00",
            },
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.rows(), [])

        status, _h, body = self.c.post(
            "/visitors",
            {
                **CREATE,
                "entry_at": "2027-01-11 08:00",
                "expected_departure": "2027-01-12 17:00",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.rows(), [("2027-01-11 08:00", "")])

        _s, _h, body = self.c.post(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-12 09:00",
                "actor": "Gate",
            },
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.rows(), [("2027-01-11 08:00", "")])

        status, _h, body = self.c.post(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 09:00",
                "actor": "Gate",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.rows(), [("2027-01-11 08:00", "2027-01-11 09:00")])
