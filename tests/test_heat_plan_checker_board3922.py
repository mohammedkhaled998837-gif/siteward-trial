"""Heat-plan checker board: checks per checker as recorded.

Hand calculation first (README, Heat-plan checks: OSHA
water/rest/shade guidance, not a federal heat standard;
readiness against the manager's own site heat plan, no quota
or all-ready target assumed), as of 2027-02-10:
- =Mona3922 <b>lead</b>: HP-A3922 site A 2027-01-20 day all
  ready; HP-B3922 site B 2027-02-01 night water+shade not
  ready; HP-C3922 site A 2027-02-05 day rest not ready,
  withdrawn; HP-D3922 site A 2027-02-15 day all ready, after.
  Live 2, all-ready 1, with gaps 1, share 50.00%, sites 2,
  latest HP-B3922 2027-02-01 night gaps water+shade, 9 days.
- Omar3922: HP-E3922 site B 2027-02-08 day all ready. Live 1,
  share 100.00%, latest 2 days before.
- Sara3922: HP-F3922 site A 2027-02-20 day all ready only,
  after. Live 0, share undefined, no live check by then.
Totals: checkers 3, live 3, all-ready 2, with gaps 1, share
66.67%, withdrawn 1, after as-of 2, water gaps 1, shade gaps
1, rest gaps 0, emergency gaps 0. CSV header + 3 rows, asof in
every row, formula name escaped. Recording Sara3922's
all-ready HP-G3922 on 2027-02-09 moves the board: live 4,
all-ready 3, share 75.00%.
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
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
MONA = "=Mona3922 <b>lead</b>"


class HeatPlanCheckerBoard3922Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3922", "Site B3922"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.check("HP-A3922", 1, "2027-01-20", "day3922", MONA)
        self.check(
            "HP-B3922",
            2,
            "2027-02-01",
            "night3922",
            MONA,
            water_status="not_ready",
            shade_status="not_ready",
            corrective_action="Refill and canopy3922",
        )
        self.check(
            "HP-C3922",
            1,
            "2027-02-05",
            "day3922",
            MONA,
            rest_status="not_ready",
            corrective_action="Rest area3922",
        )
        self.post_ok(
            f"/heat-plan/{self.pk('HP-C3922')}",
            {
                "form": "withdraw",
                "reason": "Duplicate3922",
                "actor": "Lead3922",
                "event_date": "2027-02-06",
            },
        )
        self.check("HP-D3922", 1, "2027-02-15", "day3922", MONA)
        self.check("HP-E3922", 2, "2027-02-08", "day3922", "Omar3922")
        self.check("HP-F3922", 1, "2027-02-20", "day3922", "Sara3922")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def pk(self, check_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM heat_plan_checks WHERE check_id='{check_id}'")[0][
                0
            ]
        )

    def check(
        self, check_id: str, site_id: int, day: str, shift: str, by: str, **over: str
    ) -> None:
        fields = {
            "check_id": check_id,
            "site_id": str(site_id),
            "check_date": day,
            "shift": shift,
            "checked_by": by,
            "water_status": "ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/heat-plan", fields)

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/heat-plan-checker-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Heat-plan checker board",
            "checkers: 3",
            "live checks: 3",
            "all-ready: 2",
            "with gaps: 1",
            "water gaps: 1",
            "shade gaps: 1",
            "rest gaps: 0",
            "emergency gaps: 0",
            "withdrawn: 1",
            "after as-of: 2",
            "all-ready share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "HP-B3922",
            "9 days",
            "no live check by then",
            "/heat-plan-checker-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/heat-plan-checker-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3922", text)
        self.check("HP-G3922", 1, "2027-02-09", "day3922", "Sara3922")
        moved = self.board()
        self.assertIn("live checks: 4", moved)
        self.assertIn("all-ready: 3", moved)
        self.assertIn("all-ready share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("all-ready share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live checks:", bad)
        _status, _h, text = self.c.request("GET", "/heat-plan-checker-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
