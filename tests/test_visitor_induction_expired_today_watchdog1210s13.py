"""Expired visitor induction named on Today, not only the register.

Hand calculation first (today 2027-01-11):
- VI-121013-A Sara121013 induction 2027-01-01, acknowledged
  2027-01-01, validity 7 days: valid through 2027-01-08,
  expired 3 days ago (11 - 8 = 3). Register expired: 1.
- VI-121013-B Omar121013 induction 2027-01-04, acknowledged
  2027-01-04, validity 7: valid through 2027-01-11, expires
  today.
- VI-121013-C Mona121013 induction 2027-01-10, acknowledged
  2027-01-10, validity 7: valid through 2027-01-17, in date.
Today names Sara121013 expired and Omar121013 expiring today,
never Mona121013. Correcting Sara121013 validity to 30 days
(valid through 2027-01-31) clears her from Today.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorInductionExpiredTodayTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Alpha121013",
                "street_address": "1 Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def record(self, **over: str) -> dict[str, str]:
        fields = {
            "induction_id": "VI-121013-A",
            "site_id": "1",
            "visitor_name": "Sara121013",
            "organisation": "Beta121013",
            "host_name": "Host121013",
            "inductor": "Inductor121013",
            "induction_date": "2027-01-01",
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-01",
            "ack_method": "signed sheet",
            "validity_days": "7",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_expired_and_expiring_today_named_on_today(self) -> None:
        self.post("/visitor-inductions", self.record())
        self.post(
            "/visitor-inductions",
            self.record(
                induction_id="VI-121013-B",
                visitor_name="Omar121013",
                induction_date="2027-01-04",
                ack_date="2027-01-04",
            ),
        )
        self.post(
            "/visitor-inductions",
            self.record(
                induction_id="VI-121013-C",
                visitor_name="Mona121013",
                induction_date="2027-01-10",
                ack_date="2027-01-10",
            ),
        )
        register = self.get("/visitor-inductions")
        self.assertIn("expired: 1", register)
        self.assertIn("expired 3 days ago", register)

        today = self.get("/")
        self.assertIn("Visitor inductions expired", today)
        self.assertIn("Sara121013", today)
        self.assertIn("VI-121013-A", today)
        self.assertIn("2027-01-08", today)
        self.assertIn("3 days ago", today)
        self.assertIn("Visitor inductions expiring today", today)
        self.assertIn("Omar121013", today)
        self.assertNotIn("Mona121013", today)

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM visitor_inductions WHERE induction_id='VI-121013-A'"
        ).fetchone()[0]
        conn.close()
        fields = self.record(validity_days="30")
        fields.update(
            form="correct",
            reason="validity entered wrong121013",
            actor="Manager121013",
            event_date="2027-01-11",
        )
        self.post(f"/visitor-inductions/{pk}", fields)
        today = self.get("/")
        self.assertNotIn("Sara121013", today)
        self.assertIn("Omar121013", today)
        self.assertIn("expired: 0", self.get("/visitor-inductions"))
