"""Ladder board: ladders per site at an entered date.

Hand calculation first (29 CFR 1926.1053(b)(15) names no number
of days, so the period entered per ladder counts; (b)(16) a
defective ladder is Do Not Use), as of 2027-02-10:
- Site A3542: LA1 days/30 pass 2027-01-20 due 2027-02-19
  cleared; LA2 days/7 pass 2027-01-27 due 2027-02-03 overdue
  7 days, assigned 2027-01-28 and not returned, so recall 1;
  LA3 each-use pass 2027-02-09, due before use on the 10th;
  LA4 fail 2027-02-01 do not use; LA5 never inspected; LA6
  retired apart. Live 5, cleared 1, overdue 1, due 1,
  do-not-use 1, never 1, share 1/5 = 20.00%, retired 1.
- Site B3542: LB1 days/14 pass 2027-01-27 due 2027-02-10,
  overdue on the due date itself; LB2 each-use pass
  2027-02-10 cleared; LB3 days/7 pass 2027-02-05 due
  2027-02-12 cleared, its fail 2027-02-17 is after the as-of
  date and enters no count. Live 3, cleared 2, overdue 1,
  share 2/3 = 66.67%.
- Site C3542: no ladder, share undefined.
- Site =D3542: retired ladder only, live 0, share undefined.
Totals: sites 4, with live ladders 2, without 2, live 8,
cleared 3, overdue 2, due 1, do-not-use 1, never 1, share
3/8 = 37.50%, retired 2, assigned 1, recall 1, inspections
after as-of 1. CSV header + 4 rows, as-of in every row, the
formula-leading site escaped.
Recording a pass on LA2 dated 2027-02-10 on the ladder screen
moves the board: A cleared 2, share 40.00%, recall 0; totals
cleared 4, overdue 1, share 50.00%.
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

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
BOARD = "/ladder-board?asof=2027-02-10"


class LadderBoard3542Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3542", "Site B3542", "Site C3542", "=D3542"):
            self.post_ok("/sites", {"name": name, **SITE})
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name, site_id) "
            "VALUES ('W3542-A', 'Ana3542', 1)"
        )
        conn.commit()
        conn.close()
        self.ladder("LA1", "Site A3542", "days", "30")
        self.inspect("LA1", "2027-01-20", "pass")
        self.ladder("LA2", "Site A3542", "days", "7")
        self.inspect("LA2", "2027-01-27", "pass")
        self.post_ok(
            f"/equipment/{self.pk('LA2')}/assign",
            {"employee_id": "W3542-A", "assigned_date": "2027-01-28"},
        )
        self.ladder("LA3", "Site A3542", "each_use", "")
        self.inspect("LA3", "2027-02-09", "pass")
        self.ladder("LA4", "Site A3542", "days", "30")
        self.inspect("LA4", "2027-02-01", "fail", "rung cracked3542")
        self.ladder("LA5", "Site A3542", "days", "30")
        self.ladder("LA6", "Site A3542", "days", "30")
        self.retire("LA6")
        self.ladder("LB1", "Site B3542", "days", "14")
        self.inspect("LB1", "2027-01-27", "pass")
        self.ladder("LB2", "Site B3542", "each_use", "")
        self.inspect("LB2", "2027-02-10", "pass")
        self.ladder("LB3", "Site B3542", "days", "7")
        self.inspect("LB3", "2027-02-05", "pass")
        self.inspect("LB3", "2027-02-17", "fail", "rail bent3542")
        self.ladder("LD1", "=D3542", "days", "30")
        self.retire("LD1")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def pk(self, item_id: str) -> int:
        return int(
            self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def ladder(self, item_id: str, site: str, basis: str, interval: str) -> None:
        self.post_ok(
            "/ladders",
            {
                "item_id": item_id,
                "description": f"ladder {item_id}",
                "site": site,
                "basis": basis,
                "interval_days": interval,
            },
        )

    def inspect(self, item_id: str, day: str, result: str, notes: str = "") -> None:
        self.post_ok(
            f"/ladders/{self.pk(item_id)}/inspect",
            {
                "inspection_date": day,
                "inspector": "Dina3542",
                "result": result,
                "notes": notes,
            },
        )

    def retire(self, item_id: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/retire", {"reason": "worn out3542"}
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_counts_share_and_states(self) -> None:
        body = self.get_ok(BOARD)
        for needle in (
            "sites: 4",
            "with live ladders: 2",
            "without live ladders: 2",
            "live ladders: 8",
            "cleared: 3",
            "overdue: 2",
            "due before use: 1",
            "do not use: 1",
            "never inspected: 1",
            "cleared share: 37.50%",
            "retired: 2",
            "assigned: 1",
            "recall: 1",
            "inspections after as-of: 1",
            "20.00%",
            "66.67%",
            "undefined",
            "LA2",
            "2027-02-03",
            "overdue, 7 days",
            "no live ladder",
            "/ladder-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)

    def test_csv_rows_escaped_asof_every_row(self) -> None:
        body = self.get_ok("/ladder-board.csv?asof=2027-02-10")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0][0], "asof")
        for row in rows[1:]:
            self.assertEqual(row[0], "2027-02-10")
        by_site = {row[1]: row for row in rows[1:]}
        self.assertIn("'=D3542", by_site)
        a = by_site["Site A3542"]
        self.assertIn("20.00%", a)
        self.assertIn("LA2", a)
        self.assertIn("2027-02-03", a)
        c = by_site["Site C3542"]
        self.assertIn("undefined", c)
        self.assertIn("no live ladder", c)

    def test_recording_pass_moves_board_and_refusals(self) -> None:
        self.inspect("LA2", "2027-02-10", "pass")
        body = self.get_ok(BOARD)
        for needle in (
            "cleared: 4",
            "overdue: 1",
            "cleared share: 50.00%",
            "recall: 0",
            "40.00%",
        ):
            self.assertIn(needle, body)
        no_asof = self.get_ok("/ladder-board")
        self.assertIn("live ladders: 8", no_asof)
        self.assertIn("undefined", no_asof)
        self.assertNotIn("overdue:", no_asof)
        bad = self.get_ok("/ladder-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live ladders:", bad)
        _status, _h, refused = self.c.request("GET", "/ladder-board.csv")
        self.assertIn("asof is empty", refused)


if __name__ == "__main__":
    unittest.main()
