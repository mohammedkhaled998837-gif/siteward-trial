"""Tool in-service date tomorrow is refused (reader round 60).

Hand expectation (today 2027-01-11): registering a tool put in
service 2027-01-12, the one-day typo, is refused naming both
dates and tools stay exactly 0; in service today 2027-01-11
records, tools exactly 1. Correcting that tool's in-service
date to 2027-01-12 is refused the same way and the stored date
stays 2027-01-11.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolInServiceFutureReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Tool Site reader1",
                "street_address": "9 Dock Rd",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def tool_fields(self, in_service: str) -> dict[str, str]:
        return {
            "tool_id": "TB-R1",
            "site_id": "1",
            "kind": "power",
            "name": "angle grinder reader1",
            "serial": "SN-R1",
            "location": "Tool store reader1",
            "interval_days": "30",
            "interval_basis": "site tool plan reader1",
            "decided_by": "Mona reader1",
            "in_service_date": in_service,
            "notes": "",
        }

    def test_in_service_tomorrow_refused(self) -> None:
        status, _h, body = self.c.post("/tool-board", self.tool_fields("2027-01-12"))
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM tools"), [(0,)], status)

        status, _h, body = self.c.post("/tool-board", self.tool_fields("2027-01-11"))
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM tools"), [(1,)])

        fields = self.tool_fields("2027-01-12")
        fields.pop("tool_id")
        fields.pop("site_id")
        fields.update(
            form="correct",
            reason="date typo reader1",
            actor="Mona reader1",
            event_date="2027-01-11",
        )
        _status, _h, body = self.c.post("/tool-board/1", fields)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(
            self.sql("SELECT in_service_date FROM tools"), [("2027-01-11",)]
        )
