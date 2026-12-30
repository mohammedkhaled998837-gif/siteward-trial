"""Tester board: GFCI tests per tester at a date.

Hand calculation first (README, GFCI / assured grounding
tests: 29 CFR 1926.404(b)(1)(ii)/(iii), designated competent
persons and tests recorded; no test quota or pass-rate target
is assumed), as of 2027-02-10:
- =Mona3828 <b>lead</b>: GF-A3828 pass 2027-01-20, GF-B3828
  fail 2027-02-01, GF-C3828 pass 2027-02-05 withdrawn,
  GF-A3828 pass 2027-02-15 after. Live 2, pass 1, fail 1,
  share 50.00%, items 2, sites 2, latest GF-B3828 fail
  2027-02-01, 9 days before.
- Omar3828: GF-C3828 pass 2027-02-03, GF-A3828 pass
  2027-02-08. Live 2, pass 2, share 100.00%, items 2,
  sites 1, latest GF-A3828 pass, 2 days before.
- Sara3828: GF-B3828 pass 2027-02-20 only, after. Live 0,
  share undefined, no live test by then.
Totals: testers 3, live tests 4, pass 3, fail 1, pass share
75.00%, withdrawn 1, after as-of 2. CSV header + 3 rows, asof
in every row, formula tester escaped. Recording Sara3828
passing GF-A3828 on 2027-02-09 moves the board: live 5,
pass 4, share 80.00%.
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
MONA = "=Mona3828 <b>lead</b>"


class TesterBoard3828Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3828", "Site B3828"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Tester Co3828",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.item("GF-A3828", 1)
        self.item("GF-B3828", 2)
        self.item("GF-C3828", 1)
        self.record("GF-A3828", "2027-01-20", MONA, "pass")
        self.record("GF-B3828", "2027-02-01", MONA, "fail")
        gone = self.record("GF-C3828", "2027-02-05", MONA, "pass")
        self.post_ok(
            f"/gfci/{self.pk('GF-C3828')}",
            {
                "form": "withdraw_test",
                "test_id": str(gone),
                "reason": "wrong item3828",
                "actor": "Lead3828",
                "event_date": "2027-02-05",
            },
        )
        self.record("GF-A3828", "2027-02-15", MONA, "pass")
        self.record("GF-C3828", "2027-02-03", "Omar3828", "pass")
        self.record("GF-A3828", "2027-02-08", "Omar3828", "pass")
        self.record("GF-B3828", "2027-02-20", "Sara3828", "pass")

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

    def pk(self, item_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM gfci_items WHERE item_id='{item_id}'")[0][0]
        )

    def item(self, item_id: str, site_id: int) -> None:
        self.post_ok(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": str(site_id),
                "location": f"Cabin {item_id}",
                "description": f"Receptacle {item_id}",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Lead3828",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "",
            },
        )

    def record(self, item_id: str, day: str, tester: str, result: str) -> int:
        self.post_ok(
            f"/gfci/{self.pk(item_id)}",
            {
                "form": "test",
                "tested_date": day,
                "tested_by": tester,
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": result,
                "defect": "no trip3828" if result == "fail" else "",
                "notes": "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM gfci_tests")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/tester-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Tester board",
            "testers: 3",
            "live tests: 4",
            "pass: 3",
            "fail: 1",
            "withdrawn: 1",
            "after as-of: 2",
            "pass share: 75.00%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "GF-B3828",
            "9 days",
            "no live test by then",
            "/tester-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/tester-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3828", text)
        self.record("GF-A3828", "2027-02-09", "Sara3828", "pass")
        moved = self.board()
        self.assertIn("live tests: 5", moved)
        self.assertIn("pass: 4", moved)
        self.assertIn("pass share: 80.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("pass share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live tests:", bad)
        _status, _h, text = self.c.request("GET", "/tester-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
