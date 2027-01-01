"""Respelled live fall-area location: same area, refused.

Hand calculation first (today 2027-01-11): FA-41200 at
"Roof edge41200 north", guardrail, competent Dana41200,
interval 7 days, opened 2027-01-04 -> live 1, never checked 1.
Resubmitting as FA-41200B at "roof  edge41200   north" must be
refused naming FA-41200, live stays 1. FA-41200D at
"Roof edge41200 south" stands: live 2; correcting its location
to the respelled north location must be refused naming
FA-41200, it stays south. Withdrawing FA-41200 leaves live 1;
re-recording the respelled north location as FA-41200C stands
(withdrawn does not block): live 2, withdrawn 1. Restoring
FA-41200 then must be refused naming FA-41200C, live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallLocationRespelledWd41200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard41200",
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
        self.post_ok("/fall-board", self.area_form("FA-41200"))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def pk(self, area_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM fall_areas WHERE area_id='{area_id}'")[0][0]
        )

    def live(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM fall_areas WHERE withdrawn=0")[0][0])

    def area_form(self, area_id: str, **over: str) -> dict[str, str]:
        fields = {
            "area_id": area_id,
            "site_id": "1",
            "location": "Roof edge41200 north",
            "protection_system": "guardrail system",
            "competent_person": "Dana41200",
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

    def test_respelled_live_location_refused(self) -> None:
        self.assertEqual(self.live(), 1)
        self.post_refused(
            "/fall-board",
            self.area_form("FA-41200B", location="roof  edge41200   north"),
            "FA-41200",
        )
        self.assertEqual(self.live(), 1)

        self.post_ok(
            "/fall-board",
            self.area_form("FA-41200D", location="Roof edge41200 south"),
        )
        self.assertEqual(self.live(), 2)

        south_pk = self.pk("FA-41200D")
        correct = self.area_form("FA-41200D", location="roof  edge41200   north")
        correct.pop("area_id")
        correct.pop("site_id")
        correct.update(
            {
                "form": "correct",
                "reason": "wrong edge41200",
                "actor": "Mona41200",
                "event_date": "2027-01-11",
            }
        )
        self.post_refused(f"/fall-board/{south_pk}", correct, "FA-41200")
        self.assertEqual(
            self.sql("SELECT location FROM fall_areas WHERE area_id='FA-41200D'"),
            [("Roof edge41200 south",)],
        )
        self.assertEqual(self.live(), 2)

        north_pk = self.pk("FA-41200")
        self.post_ok(
            f"/fall-board/{north_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice41200",
                "actor": "Mona41200",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(), 1)

        self.post_ok(
            "/fall-board",
            self.area_form("FA-41200C", location="roof  edge41200   north"),
        )
        self.assertEqual(self.live(), 2)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_areas WHERE withdrawn=1"), [(1,)]
        )

        self.post_refused(
            f"/fall-board/{north_pk}",
            {
                "form": "restore",
                "reason": "sheet confirmed41200",
                "actor": "Mona41200",
                "event_date": "2027-01-11",
            },
            "FA-41200C",
        )
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
