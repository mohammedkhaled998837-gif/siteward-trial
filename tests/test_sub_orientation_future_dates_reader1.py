"""Subcontractor orientation happened dates typed tomorrow refused.

Hand expectation, today 2027-01-11: a session held and an
acknowledgement given are things that happened, so session_date
or ack_date typed one day late (2027-01-12, the usual typo) is
refused naming the date and today, and nothing is stored. A
future acknowledgement would also count a worker as instructed
before he acknowledged. Dates today record normally.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SubOrientationFutureDatesReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/sites",
            {
                "name": "S",
                "street_address": "1 Rd",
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

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def add_session(self, session_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/subcontractor-orientation",
            {
                "session_id": "SO-1",
                "site_id": "1",
                "company_name": "Acme Steel",
                "session_date": session_date,
                "presenter": "Dana",
                "topics": "Fall protection",
                "notes": "",
            },
        )
        return status, str(body)

    def test_tomorrow_session_and_ack_refused(self) -> None:
        _status, body = self.add_session("2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_sessions"), [(0,)]
        )

        status, _body = self.add_session("2027-01-11")
        self.assertTrue(status.startswith("303"), status)
        pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]

        _status, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "A-1",
                "person_name": "Omar",
                "trade": "Ironworker",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-12",
                "ack_method": "signed",
            },
        )
        self.assertIn("2027-01-12", str(body))
        self.assertIn("2027-01-11", str(body))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_attendees"), [(0,)]
        )

        status, _h, _b = self.c.post(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "A-1",
                "person_name": "Omar",
                "trade": "Ironworker",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-11",
                "ack_method": "signed",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT ack_date FROM sub_orientation_attendees"),
            [("2027-01-11",)],
        )
