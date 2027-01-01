"""Hand: today 2027-01-11; Sara induction 2027-01-08 pending
3 days named Today; Omar acknowledged absent; ack clears Sara."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InductionMorning2380Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2380",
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def record(self, **over: str) -> dict[str, str]:
        fields = {
            "induction_id": "VI-2380-A",
            "site_id": "1",
            "visitor_name": "Sara2380",
            "organisation": "Beta2380",
            "host_name": "Host2380",
            "inductor": "Inductor2380",
            "induction_date": "2027-01-08",
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "not_acknowledged",
            "ack_date": "",
            "ack_method": "",
            "validity_days": "30",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_pending_induction_named_on_today_until_acknowledged(self) -> None:
        self.post("/visitor-inductions", self.record())
        self.post(
            "/visitor-inductions",
            self.record(
                induction_id="VI-2380-B",
                visitor_name="Omar2380",
                induction_date="2027-01-10",
                acknowledgement="acknowledged",
                ack_date="2027-01-10",
                ack_method="signed sheet",
            ),
        )
        register = self.get("/visitor-inductions")
        self.assertIn("pending acknowledgement: 1", register)
        for _ in range(2):  # reopen keeps it
            today = self.get("/")
            self.assertIn("Induction acknowledgement pending", today)
            self.assertIn("Sara2380", today)
            self.assertIn("Alpha Yard2380", today)
            self.assertIn("2027-01-08", today)
            self.assertIn("3 days", today)
            self.assertNotIn("Omar2380", today)
            self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM visitor_inductions WHERE induction_id='VI-2380-A'"
        ).fetchone()[0]
        conn.close()
        fields = self.record(
            acknowledgement="acknowledged",
            ack_date="2027-01-11",
            ack_method="signed sheet",
        )
        fields.update(
            form="correct",
            reason="signed Monday2380",
            actor="Manager2380",
            event_date="2027-01-11",
        )
        self.post(f"/visitor-inductions/{pk}", fields)
        self.assertNotIn("Sara2380", self.get("/"))
        self.assertIn("pending acknowledgement: 0", self.get("/visitor-inductions"))
