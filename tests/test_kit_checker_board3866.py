"""Kit checker board: first-aid kit checks per checker.

Hand calculation first (README, First-aid kits: 29 CFR
1926.50(d)(2) kits checked at least weekly; no check quota or
complete-rate target is assumed), as of 2027-02-10:
- =Mona3866 <b>lead</b>: FA-A3866 complete 2027-01-20,
  FA-B3866 missing 2027-02-01, FA-C3866 complete 2027-02-05
  withdrawn, FA-A3866 complete 2027-02-15 after. Live 2,
  complete 1, missing 1, share 50.00%, kits 2, sites 2,
  latest FA-B3866 missing 2027-02-01, 9 days before.
- Omar3866: FA-C3866 complete 2027-02-03 (kit later
  withdrawn), FA-A3866 complete 2027-02-08. Live 1,
  complete 1, share 100.00%, kits 1, sites 1, latest
  FA-A3866 complete, 2 days before.
- Sara3866: FA-B3866 complete 2027-02-20 only, after.
  Live 0, share undefined, no live check by then.
Totals: checkers 3, live checks 3, complete 2, missing 1,
complete share 66.67%, withdrawn 1, on withdrawn kits 1,
after as-of 2. CSV header + 3 rows, asof in every row,
formula checker escaped. Recording Sara3866 checking
FA-A3866 complete on 2027-02-09 moves the board: live 4,
complete 3, share 75.00%.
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
MONA = "=Mona3866 <b>lead</b>"


class KitCheckerBoard3866Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3866", "Site B3866"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Checker Co3866",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.kit("FA-A3866", 1)
        self.kit("FA-B3866", 2)
        self.kit("FA-C3866", 1)
        self.record("FA-A3866", "2027-01-20", MONA, "complete")
        self.record("FA-B3866", "2027-02-01", MONA, "missing")
        gone = self.record("FA-C3866", "2027-02-05", MONA, "complete")
        self.post_ok(
            f"/first-aid/{self.pk('FA-C3866')}",
            {
                "form": "withdraw_check",
                "check_id": str(gone),
                "reason": "wrong kit3866",
                "actor": "Lead3866",
                "event_date": "2027-02-05",
            },
        )
        self.record("FA-A3866", "2027-02-15", MONA, "complete")
        self.record("FA-C3866", "2027-02-03", "Omar3866", "complete")
        self.record("FA-A3866", "2027-02-08", "Omar3866", "complete")
        self.record("FA-B3866", "2027-02-20", "Sara3866", "complete")
        self.post_ok(
            f"/first-aid/{self.pk('FA-C3866')}",
            {
                "form": "withdraw",
                "reason": "kit retired3866",
                "actor": "Lead3866",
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

    def pk(self, kit_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM first_aid_kits WHERE kit_id='{kit_id}'")[0][0]
        )

    def kit(self, kit_id: str, site_id: int) -> None:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": str(site_id),
                "location": f"Cabin {kit_id}",
                "contents": "bandages; gauze",
                "responsible": "Lead3866",
                "placed_date": "2027-01-04",
                "check_interval_days": "7",
                "notes": "",
            },
        )

    def record(self, kit_id: str, day: str, checker: str, result: str) -> int:
        self.post_ok(
            f"/first-aid/{self.pk(kit_id)}",
            {
                "form": "check",
                "checked_date": day,
                "checked_by": checker,
                "result": result,
                "missing_items": "bandages" if result == "missing" else "",
                "notes": "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM first_aid_checks")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/kit-checker-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Kit checker board",
            "checkers: 3",
            "live checks: 3",
            "complete: 2",
            "missing: 1",
            "withdrawn: 1",
            "on withdrawn kits: 1",
            "after as-of: 2",
            "complete share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "FA-B3866",
            "9 days",
            "no live check by then",
            "/kit-checker-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/kit-checker-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3866", text)
        self.record("FA-A3866", "2027-02-09", "Sara3866", "complete")
        moved = self.board()
        self.assertIn("live checks: 4", moved)
        self.assertIn("complete: 3", moved)
        self.assertIn("complete share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("complete share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live checks:", bad)
        _status, _h, text = self.c.request("GET", "/kit-checker-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
