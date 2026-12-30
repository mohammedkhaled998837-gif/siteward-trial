"""Heat-plan board: checks per site at an entered date.

Hand calculation first (as-of 2027-07-11):
- =North3607: HP-A1 07-10 day all ready; HP-A2 07-11 night
  water+shade not ready; HP-A3 07-09 rest not ready, withdrawn.
  Live 2, all-ready 1, with gaps 1, share 50.00%, latest
  2027-07-11 night, gaps water+shade, withdrawn 1.
- South3607: HP-B1 07-11 day shade not ready; HP-B2 07-12 day
  all ready (after as-of, in no count). Live 1, all-ready 0,
  share 0.00%, latest gaps shade.
- Empty3607: live 0, share undefined, no live check named.
Board: sites 3, live 3, all-ready 1, with gaps 2, water gaps 1,
shade gaps 2, rest 0, emergency 0, share 33.33%, withdrawn 1,
after as-of 1. Correct HP-B1 shade -> ready on the heat-plan
screen: all-ready 2, shade gaps 1, share 66.67%.
CSV: header + 3 site rows, as-of in every row, formula site
escaped. No as-of: live counts only, share undefined, CSV
refused naming asof. Bad as-of named, no counts.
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


class HeatPlanBoard3607Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 12)))
        for name in ("=North3607", "South3607", "Empty3607"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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
            "check_id": "HP-A1",
            "site_id": "1",
            "check_date": "2027-07-10",
            "shift": "day3607",
            "checked_by": "Dina3607",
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

    def seed(self) -> None:
        self.check()
        self.check(
            check_id="HP-A2",
            check_date="2027-07-11",
            shift="night3607",
            checked_by="<Lead3607>",
            water_status="not_ready",
            shade_status="not_ready",
            corrective_action="Refill and canopy3607",
        )
        self.check(
            check_id="HP-A3",
            check_date="2027-07-09",
            rest_status="not_ready",
            corrective_action="Rest area3607",
        )
        self.post_ok(
            f"/heat-plan/{self.pk('HP-A3')}",
            {
                "form": "withdraw",
                "reason": "Duplicate3607",
                "actor": "Dina3607",
                "event_date": "2027-07-12",
            },
        )
        self.check(
            check_id="HP-B1",
            site_id="2",
            check_date="2027-07-11",
            shade_status="not_ready",
            corrective_action="Canopy3607",
        )
        self.check(check_id="HP-B2", site_id="2", check_date="2027-07-12")

    def test_board_hand_calc_csv_and_screen_move(self) -> None:
        self.seed()
        body = self.get_ok("/heat-plan-board?asof=2027-07-11")
        for needle in (
            "Heat-plan board",
            "sites: 3",
            "live: 3",
            "all-ready: 1",
            "with gaps: 2",
            "water gaps: 1",
            "shade gaps: 2",
            "rest gaps: 0",
            "emergency gaps: 0",
            "all-ready share: 33.33%",
            "withdrawn: 1",
            "after as-of: 1",
            "=North3607",
            "50.00%",
            "South3607",
            "0.00%",
            "Empty3607",
            "undefined",
            "no live check",
            "2027-07-11",
            "night3607",
            "&lt;Lead3607&gt;",
            "gaps: water, shade",
            "gaps: shade",
            "/heat-plan-board.csv?asof=2027-07-11",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<Lead3607>", body)

        status, _h, raw = self.c.request("GET", "/heat-plan-board.csv?asof=2027-07-11")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4, rows)
        self.assertTrue(all(r[0] == "2027-07-11" for r in rows[1:]), rows)
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=North3607", by_site)
        north = by_site["'=North3607"]
        self.assertEqual(north[2:6], ["2", "1", "1", "50.00%"], north)
        self.assertEqual(by_site["South3607"][2:6], ["1", "0", "1", "0.00%"])
        self.assertEqual(by_site["Empty3607"][5], "undefined")

        # Correcting on the heat-plan screen moves the board.
        self.post_ok(
            f"/heat-plan/{self.pk('HP-B1')}",
            {
                "form": "correct",
                "check_date": "2027-07-11",
                "shift": "day3607",
                "checked_by": "Dina3607",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "",
                "notes": "",
                "reason": "Canopy up3607",
                "actor": "Dina3607",
                "event_date": "2027-07-11",
            },
        )
        body = self.get_ok("/heat-plan-board?asof=2027-07-11")
        self.assertIn("all-ready: 2", body)
        self.assertIn("shade gaps: 1", body)
        self.assertIn("all-ready share: 66.67%", body)

    def test_no_asof_and_bad_asof(self) -> None:
        self.seed()
        body = self.get_ok("/heat-plan-board")
        self.assertIn("live: 4", body)
        self.assertIn("all-ready share: undefined", body)
        self.assertIn("no date is assumed", body)
        _s, _h, raw = self.c.request("GET", "/heat-plan-board.csv")
        self.assertIn("asof is empty", raw)
        body = self.get_ok("/heat-plan-board?asof=2027-02-29")
        self.assertIn("not a valid YYYY-MM-DD date", body)
        self.assertNotIn("all-ready share:", body)
