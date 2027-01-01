"""Respelled fall check ID: refused naming the standing ID.

Hand calculation first (today 2027-01-11, entered interval 7):
area FA 59000 opened 2027-01-04, check FC 59000 ready 2027-01-04
by Dana59000, findings "anchors sound59000" -> live checks 1,
next due 2027-01-11. Re-recording the ID respelled "fc  59000"
(lowercase, double space) with different content (2027-01-05,
Omar59000) must be refused naming FC 59000, live checks stay 1;
the content differs on purpose so only the ID guard can refuse.
A genuinely different ID FC 59001 stands: live checks 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallCheckIdRespelledWd59000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard59000",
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
                "area_id": "FA 59000",
                "site_id": "1",
                "location": "Roof edge59000 north",
                "protection_system": "guardrail system",
                "competent_person": "Dana59000",
                "check_interval_days": "7",
                "opened_date": "2027-01-04",
                "notes": "",
            },
        )
        self.post_ok(f"/fall-board/{self.pk()}/check", self.check_form("FC 59000"))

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

    def check_form(self, check_id: str, **over: str) -> dict[str, str]:
        fields = {
            "check_id": check_id,
            "checked_date": "2027-01-04",
            "checked_by": "Dana59000",
            "result": "ready",
            "findings": "anchors sound59000",
        }
        fields.update(over)
        return fields

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        self.assertIn(needle, body, (path, status, body[-600:]))

    def test_respelled_check_id_refused(self) -> None:
        self.assertEqual(self.live(), 1)
        self.post_refused(
            f"/fall-board/{self.pk()}/check",
            self.check_form(
                "fc  59000",
                checked_date="2027-01-05",
                checked_by="Omar59000",
                findings="anchors rechecked59000",
            ),
            "FC 59000",
        )
        self.assertEqual(self.live(), 1)

        self.post_ok(
            f"/fall-board/{self.pk()}/check",
            self.check_form(
                "FC 59001",
                checked_date="2027-01-05",
                checked_by="Omar59000",
                findings="anchors rechecked59000",
            ),
        )
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
