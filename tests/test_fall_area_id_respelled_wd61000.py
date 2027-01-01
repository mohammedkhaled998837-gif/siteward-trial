"""Respelled fall area ID: same area, refused naming standing ID.

Hand calculation first (today 2027-01-11): "FA 61000" at
"Roof edge61000 north", guardrail, competent Dana61000, interval
7 days, opened 2027-01-04 -> live 1, never checked 1. A different
area at "Roof edge61000 south" with ID "fa  61000" (lowercase,
double space) must be refused naming "FA 61000", live stays 1;
location differs, so only the ID guard can refuse it. "FA 61001"
at south stands: live 2. Withdrawing "FA 61000" leaves live 1;
re-recording "fa  61000" at north is still refused naming the
standing ID, live stays 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallAreaIdRespelledWd61000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard61000",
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
        self.post_ok("/fall-board", self.area_form("FA 61000"))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def live(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM fall_areas WHERE withdrawn=0")[0][0])

    def area_form(self, area_id: str, **over: str) -> dict[str, str]:
        fields = {
            "area_id": area_id,
            "site_id": "1",
            "location": "Roof edge61000 north",
            "protection_system": "guardrail system",
            "competent_person": "Dana61000",
            "check_interval_days": "7",
            "opened_date": "2027-01-04",
            "notes": "",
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

    def test_respelled_area_id_refused(self) -> None:
        self.assertEqual(self.live(), 1)
        self.post_refused(
            "/fall-board",
            self.area_form("fa  61000", location="Roof edge61000 south"),
            "FA 61000",
        )
        self.assertEqual(self.live(), 1)

        self.post_ok(
            "/fall-board",
            self.area_form("FA 61001", location="Roof edge61000 south"),
        )
        self.assertEqual(self.live(), 2)

        north_pk = int(
            self.sql("SELECT id FROM fall_areas WHERE area_id='FA 61000'")[0][0]
        )
        self.post_ok(
            f"/fall-board/{north_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice61000",
                "actor": "Mona61000",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(), 1)
        self.post_refused("/fall-board", self.area_form("fa  61000"), "FA 61000")
        self.assertEqual(self.live(), 1)


if __name__ == "__main__":
    unittest.main()
