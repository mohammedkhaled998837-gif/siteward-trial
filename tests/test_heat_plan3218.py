"""Heat illness plan checks: water/shade/rest/emergency per shift.

Hand calculation first (today 2027-07-12):
- HP-1 2027-07-11 day: all four ready.
- HP-2 2027-07-11 night: water+shade not_ready, rest+emergency
  ready, corrective action named.
- HP-3 2027-07-12 day: shade not_ready only.
Live 3, all-ready 1, with gaps 2, gaps water 1 / shade 2 /
rest 0 / emergency 0, all-ready share 33.33%.
Correct HP-3 shade -> ready: all-ready 2, shade gaps 1, 66.67%.
Withdraw HP-2: live 2, all-ready 2, 100.00%. Restore: live 3,
all-ready 2, 66.67%. Export header + 3 rows, formula escaped.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatPlan3218Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 12)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Plan Site3218",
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

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def check(self, **over: str) -> None:
        fields = {
            "check_id": "HP-1",
            "site_id": "1",
            "check_date": "2027-07-11",
            "shift": "day3218",
            "checked_by": "Dina3218",
            "water_status": "ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/heat-plan", fields)

    def pk(self, check_id: str) -> int:
        return int(
            self.sql("SELECT id FROM heat_plan_checks WHERE check_id=?", (check_id,))[
                0
            ][0]
        )

    def test_checks_gaps_correct_withdraw_export(self) -> None:
        body = self.get_ok("/heat-plan")
        self.assertIn("all-ready share: undefined", body)
        self.check()
        self.check(
            check_id="HP-2",
            shift="night3218",
            water_status="not_ready",
            shade_status="not_ready",
            corrective_action="=Refill bowser and move shade3218",
        )
        self.check(
            check_id="HP-3",
            check_date="2027-07-12",
            shade_status="not_ready",
            corrective_action="Erect canopy3218",
        )
        body = self.get_ok("/heat-plan")
        self.assertIn("Live heat-plan checks: 3", body)
        self.assertIn("all-ready: 1", body)
        self.assertIn("with gaps: 2", body)
        self.assertIn("water gaps: 1", body)
        self.assertIn("shade gaps: 2", body)
        self.assertIn("rest gaps: 0", body)
        self.assertIn("emergency gaps: 0", body)
        self.assertIn("all-ready share: 33.33%", body)
        self.assertIn("no federal heat standard", body)

        # Refusals by name, nothing stored.
        for over, needle in (
            ({"check_id": "hp-1", "shift": "swing3218"}, "already recorded"),
            (
                {"check_id": "HP-9", "shift": "DAY3218"},
                "already has a live heat-plan check",
            ),
            (
                {"check_id": "HP-9", "shift": "swing3218", "water_status": ""},
                "water_status is not chosen",
            ),
            (
                {
                    "check_id": "HP-9",
                    "shift": "swing3218",
                    "rest_status": "not_ready",
                    "corrective_action": "",
                },
                "corrective_action is empty",
            ),
            ({"check_id": "HP-9", "shift": ""}, "shift is empty"),
            (
                {"check_id": "HP-9", "shift": "swing3218", "checked_by": ""},
                "checked_by is empty",
            ),
            (
                {"check_id": "HP-9", "shift": "swing3218", "site_id": "99"},
                "not chosen",
            ),
            (
                {"check_id": "HP-9", "shift": "swing3218", "check_date": "2027-02-29"},
                "not a valid",
            ),
        ):
            fields = {
                "check_id": "HP-9",
                "site_id": "1",
                "check_date": "2027-07-11",
                "shift": "swing3218",
                "checked_by": "Dina3218",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "",
                "notes": "",
            }
            fields.update(over)
            _s, _h, resp = self.c.post("/heat-plan", fields)
            self.assertIn(needle, resp, over)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM heat_plan_checks"), [(3,)])

        # Correct HP-3: shade ready now.
        self.post_ok(
            f"/heat-plan/{self.pk('HP-3')}",
            {
                "form": "correct",
                "check_date": "2027-07-12",
                "shift": "day3218",
                "checked_by": "Dina3218",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "",
                "notes": "",
                "reason": "Canopy up3218",
                "actor": "Dina3218",
                "event_date": "2027-07-12",
            },
        )
        body = self.get_ok("/heat-plan")
        self.assertIn("all-ready: 2", body)
        self.assertIn("shade gaps: 1", body)
        self.assertIn("all-ready share: 66.67%", body)
        detail = self.get_ok(f"/heat-plan/{self.pk('HP-3')}")
        self.assertIn("shade_status not_ready -&gt; ready", detail)

        # Withdraw HP-2, then restore it.
        self.post_ok(
            f"/heat-plan/{self.pk('HP-2')}",
            {
                "form": "withdraw",
                "reason": "Night shift cancelled3218",
                "actor": "Dina3218",
                "event_date": "2027-07-12",
            },
        )
        body = self.get_ok("/heat-plan")
        self.assertIn("Live heat-plan checks: 2", body)
        self.assertIn("all-ready share: 100.00%", body)
        self.post_ok(
            f"/heat-plan/{self.pk('HP-2')}",
            {
                "form": "restore",
                "reason": "Night shift ran3218",
                "actor": "Dina3218",
                "event_date": "2027-07-12",
            },
        )
        body = self.get_ok("/heat-plan")
        self.assertIn("Live heat-plan checks: 3", body)
        self.assertIn("all-ready share: 66.67%", body)

        rows = list(csv.reader(io.StringIO(self.get_ok("/heat-plan.csv"))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "check_id")
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Refill bowser and move shade3218", flat)


if __name__ == "__main__":
    unittest.main()
