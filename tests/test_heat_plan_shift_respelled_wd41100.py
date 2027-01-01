"""Heat-plan check shift respelled duplicate (wd41100).

Hand calculation first (today 2027-07-12):
- HP-41100, 2027-07-11, shift "Day 41100", Mona41100, all ready:
  live 1, all-ready 1.
- Resubmit HP-41100B same site/date, shift "day  41100" (double
  space), Omar41100: refused naming HP-41100, live stays 1.
- Different shift "Night 41100" HP-41100C: live 2.
- Correct HP-41100C shift to "day  41100": refused, shift stands.
- Withdraw HP-41100: live 1. Re-record "day  41100" HP-41100D
  stands (withdrawn does not block): live 2, withdrawn 1.
- Restore HP-41100: refused naming HP-41100D, live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatPlanShiftRespelledWd41100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 12)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Plan Site41100",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def check(self, **over: str) -> tuple[str, str]:
        fields = {
            "check_id": "HP-41100",
            "site_id": "1",
            "check_date": "2027-07-11",
            "shift": "Day 41100",
            "checked_by": "Mona41100",
            "water_status": "ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/heat-plan", fields)
        return status, str(body)

    def pk(self, check_id: str) -> int:
        return int(
            self.sql("SELECT id FROM heat_plan_checks WHERE check_id=?", (check_id,))[
                0
            ][0]
        )

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM heat_plan_checks WHERE withdrawn=0")[0][0]
        )

    def test_respelled_shift_refused_every_door(self) -> None:
        status, _body = self.check()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, body = self.check(
            check_id="HP-41100B", shift="day  41100", checked_by="Omar41100"
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("HP-41100", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.check(check_id="HP-41100C", shift="Night 41100")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        # Correcting the night check into the respelled day shift.
        _s, _h, body = self.c.post(
            f"/heat-plan/{self.pk('HP-41100C')}",
            {
                "form": "correct",
                "check_date": "2027-07-11",
                "shift": "day  41100",
                "checked_by": "Mona41100",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "",
                "notes": "",
                "reason": "Shift renamed41100",
                "actor": "Mona41100",
                "event_date": "2027-07-12",
            },
        )
        self.assertIn("HP-41100", body)
        self.assertEqual(
            self.sql("SELECT shift FROM heat_plan_checks WHERE check_id='HP-41100C'"),
            [("Night 41100",)],
        )

        self.post_ok(
            f"/heat-plan/{self.pk('HP-41100')}",
            {
                "form": "withdraw",
                "reason": "Entered twice41100",
                "actor": "Mona41100",
                "event_date": "2027-07-12",
            },
        )
        self.assertEqual(self.live(), 1)

        status, _body = self.check(check_id="HP-41100D", shift="day  41100")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM heat_plan_checks WHERE withdrawn=1"),
            [(1,)],
        )

        _s, _h, body = self.c.post(
            f"/heat-plan/{self.pk('HP-41100')}",
            {
                "form": "restore",
                "reason": "Sheet confirmed41100",
                "actor": "Mona41100",
                "event_date": "2027-07-12",
            },
        )
        self.assertIn("HP-41100D", body)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
