"""Identical live fall check under a new id: refused.

Hand calculation first (today 2027-01-11, entered interval 7):
FA-15000 opened 2027-01-01, check FC-15000 ready 2027-01-04 by
Dana15000, findings "anchors sound15000" -> next due 2027-01-11,
live checks 1. Resubmitting the identical check under FC-15000B
must be refused naming FC-15000, live checks stay 1. A different
checker (Omar15000, same date) stands: live checks 2. Withdrawing
FC-15000 leaves live 1; re-recording the identical check as
FC-15000C stands (withdrawn does not block): live 2. Restoring
FC-15000 then must be refused naming FC-15000C, live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallCheckDuplicateWd15000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard15000",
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
                "area_id": "FA-15000",
                "site_id": "1",
                "location": "Roof edge15000 north",
                "protection_system": "guardrail system",
                "competent_person": "Dana15000",
                "check_interval_days": "7",
                "opened_date": "2027-01-01",
                "notes": "",
            },
        )
        self.post_ok(f"/fall-board/{self.pk()}/check", self.check_form("FC-15000"))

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
            "checked_by": "Dana15000",
            "result": "ready",
            "findings": "anchors sound15000",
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

    def test_identical_live_check_refused(self) -> None:
        self.assertEqual(self.live(), 1)
        self.post_refused(
            f"/fall-board/{self.pk()}/check",
            self.check_form("FC-15000B", checked_by="dana15000"),
            "FC-15000",
        )
        self.assertEqual(self.live(), 1)

        self.post_ok(
            f"/fall-board/{self.pk()}/check",
            self.check_form("FC-15000D", checked_by="Omar15000"),
        )
        self.assertEqual(self.live(), 2)

        first_pk = self.sql(
            "SELECT id FROM fall_area_checks WHERE check_id='FC-15000'"
        )[0][0]
        self.post_ok(
            f"/fall-board/{self.pk()}",
            {
                "form": "check_withdraw",
                "check_pk": str(first_pk),
                "reason": "entered twice15000",
                "actor": "Mona15000",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(), 1)

        self.post_ok(f"/fall-board/{self.pk()}/check", self.check_form("FC-15000C"))
        self.assertEqual(self.live(), 2)

        self.post_refused(
            f"/fall-board/{self.pk()}",
            {
                "form": "check_restore",
                "check_pk": str(first_pk),
                "reason": "sheet confirmed15000",
                "actor": "Mona15000",
                "event_date": "2027-01-11",
            },
            "FC-15000C",
        )
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
