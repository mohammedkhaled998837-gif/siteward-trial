"""Fall checker board: fall-area readiness checks per checker.

Hand calculation first (README, Fall protection board: 29 CFR
1926.501 requires fall protection at height and 1926.502 sets
system criteria; no check quota or ready-rate target is
assumed), as of 2027-02-10:
- =Mona3891 <b>lead</b>: FB-A3891 ready 2027-01-20, FB-B3891
  not_ready 2027-02-01, FB-C3891 ready 2027-02-05 withdrawn,
  FB-A3891 ready 2027-02-15 after. Live 2, ready 1, not ready
  1, share 50.00%, areas 2, sites 2, latest FB-B3891
  not_ready 2027-02-01, 9 days before.
- Omar3891: FB-C3891 ready 2027-02-03 (area later withdrawn),
  FB-A3891 ready 2027-02-08. Live 1, ready 1, share 100.00%,
  areas 1, sites 1, latest FB-A3891 ready, 2 days before.
- Sara3891: FB-B3891 ready 2027-02-20 only, after. Live 0,
  share undefined, no live check by then.
Totals: checkers 3, live checks 3, ready 2, not ready 1, ready
share 66.67%, withdrawn 1, on withdrawn areas 1, after as-of 2.
CSV header + 3 rows, asof in every row, formula checker escaped.
Recording Sara3891 checking FB-A3891 ready on 2027-02-09 moves
the board: live 4, ready 3, share 75.00%.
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
MONA = "=Mona3891 <b>lead</b>"


class FallCheckerBoard3891Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3891", "Site B3891"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Checker Co3891",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.area("FB-A3891", 1)
        self.area("FB-B3891", 2)
        self.area("FB-C3891", 1)
        self.record("FC-A1-3891", "FB-A3891", "2027-01-20", MONA, "ready")
        self.record("FC-B1-3891", "FB-B3891", "2027-02-01", MONA, "not_ready")
        gone = self.record("FC-C1-3891", "FB-C3891", "2027-02-05", MONA, "ready")
        self.post_ok(
            f"/fall-board/{self.pk('FB-C3891')}",
            {
                "form": "check_withdraw",
                "check_pk": str(gone),
                "reason": "wrong area3891",
                "actor": "Lead3891",
                "event_date": "2027-02-05",
            },
        )
        self.record("FC-A2-3891", "FB-A3891", "2027-02-15", MONA, "ready")
        self.record("FC-C2-3891", "FB-C3891", "2027-02-03", "Omar3891", "ready")
        self.record("FC-A3-3891", "FB-A3891", "2027-02-08", "Omar3891", "ready")
        self.record("FC-B2-3891", "FB-B3891", "2027-02-20", "Sara3891", "ready")
        self.post_ok(
            f"/fall-board/{self.pk('FB-C3891')}",
            {
                "form": "withdraw",
                "reason": "area retired3891",
                "actor": "Lead3891",
                "event_date": "2027-02-09",
            },
        )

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

    def pk(self, area_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM fall_areas WHERE area_id='{area_id}'")[0][0]
        )

    def area(self, area_id: str, site_id: int) -> None:
        self.post_ok(
            "/fall-board",
            {
                "area_id": area_id,
                "site_id": str(site_id),
                "location": f"Roof {area_id}",
                "protection_system": "guardrail system",
                "competent_person": "Lead3891",
                "check_interval_days": "7",
                "opened_date": "2027-01-04",
                "notes": "",
            },
        )

    def record(
        self, check_id: str, area_id: str, day: str, checker: str, result: str
    ) -> int:
        self.post_ok(
            f"/fall-board/{self.pk(area_id)}/check",
            {
                "check_id": check_id,
                "checked_date": day,
                "checked_by": checker,
                "result": result,
                "findings": "rail loose3891" if result == "not_ready" else "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM fall_area_checks")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/fall-checker-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Fall checker board",
            "checkers: 3",
            "live checks: 3",
            "ready: 2",
            "not ready: 1",
            "withdrawn: 1",
            "on withdrawn areas: 1",
            "after as-of: 2",
            "ready share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "FB-B3891",
            "9 days",
            "no live check by then",
            "/fall-checker-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/fall-checker-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3891", text)
        self.record("FC-A4-3891", "FB-A3891", "2027-02-09", "Sara3891", "ready")
        moved = self.board()
        self.assertIn("live checks: 4", moved)
        self.assertIn("ready: 3", moved)
        self.assertIn("ready share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("ready share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live checks:", bad)
        _status, _h, text = self.c.request("GET", "/fall-checker-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
