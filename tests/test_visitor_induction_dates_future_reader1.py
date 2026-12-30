"""Visitor induction/acknowledgement tomorrow refused (real day).

Hand expectation, today pinned 2027-01-11: an induction dated
2027-01-12 (tomorrow, the one-day typo) cannot have happened, so
it is refused naming the date and records stay exactly 0. An
induction today acknowledged tomorrow 2027-01-12 is likewise
refused naming the date, records still 0. Induction and
acknowledgement both today 2027-01-11 record exactly 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

CREATE = {
    "induction_id": "VI-FUT",
    "site_id": "1",
    "visitor_name": "Amal",
    "organisation": "Acme",
    "host_name": "Host",
    "inductor": "Inductor",
    "topics": "assembly point, PPE",
    "escort": "escorted",
    "acknowledgement": "acknowledged",
    "ack_method": "signed sheet",
    "validity_days": "30",
    "notes": "",
}


class VisitorInductionDatesFutureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Induction Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def count(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT COUNT(*) FROM visitor_inductions").fetchall()
        conn.close()
        return rows

    def test_future_dates_refused(self):
        _s, _h, body = self.c.post(
            "/visitor-inductions",
            {
                **CREATE,
                "induction_date": "2027-01-12",
                "ack_date": "2027-01-12",
            },
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.count(), [(0,)])

        _s, _h, body = self.c.post(
            "/visitor-inductions",
            {
                **CREATE,
                "induction_date": "2027-01-11",
                "ack_date": "2027-01-12",
            },
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.count(), [(0,)])

        status, _h, body = self.c.post(
            "/visitor-inductions",
            {
                **CREATE,
                "induction_date": "2027-01-11",
                "ack_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.count(), [(1,)])
