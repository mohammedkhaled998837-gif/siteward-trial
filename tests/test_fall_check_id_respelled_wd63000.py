"""Respelled fall check ID: refused naming the standing spelling.

Hand calculation first (today 2027-01-11, entered interval 7 days):
FA-63000 opened 2027-01-01; check "FC 63000" ready 2027-01-04 by
Dana63000, findings "anchors sound63000" -> live checks 1, next due
2027-01-11. A different check (Omar63000, 2027-01-05, findings
"harness points63000") under "fc  63000" (lowercase, double space)
must be refused naming "FC 63000"; live checks stay 1. Content
differs on purpose so only the ID door can refuse. The same
different check under a truly different ID "FC 63001" stands:
live checks 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallCheckIdRespelledWd63000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard63000",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FA-63000",
                "site_id": "1",
                "location": "Roof edge63000 north",
                "protection_system": "guardrail system",
                "competent_person": "Dana63000",
                "check_interval_days": "7",
                "opened_date": "2027-01-01",
                "notes": "",
            },
        )
        self.post_ok(
            f"/fall-board/{self.pk()}/check",
            {
                "check_id": "FC 63000",
                "checked_date": "2027-01-04",
                "checked_by": "Dana63000",
                "result": "ready",
                "findings": "anchors sound63000",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def pk(self) -> int:
        return int(self.sql("SELECT id FROM fall_areas")[0][0])

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM fall_area_checks WHERE withdrawn=0")[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def test_respelled_check_id_refused(self) -> None:
        self.assertEqual(self.live(), 1)
        different = {
            "checked_date": "2027-01-05",
            "checked_by": "Omar63000",
            "result": "ready",
            "findings": "harness points63000",
        }
        status, _h, body = self.c.post(
            f"/fall-board/{self.pk()}/check",
            {"check_id": "fc  63000", **different},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("FC 63000", body)
        self.assertEqual(self.live(), 1)

        self.post_ok(
            f"/fall-board/{self.pk()}/check",
            {"check_id": "FC 63001", **different},
        )
        self.assertEqual(self.live(), 2)
