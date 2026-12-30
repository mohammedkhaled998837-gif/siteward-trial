"""Scaffold board: scaffolds per site at an entered date.

Hand calculation first (29 CFR 1926.451(f)(3): competent-person
inspection before each work shift; no paragraph sets a tag or an
inspection interval, so the interval stays the one entered per
scaffold and the board is read at a date the manager enters),
as of 2027-02-10:
- Site A3496: SC-A1 erected 2027-01-01 every 7 days, pass
  2027-01-20 -> due 2027-01-27, overdue 14 days (a later pass
  2027-02-15 is after the as-of date and enters nothing then);
  SC-A2 erected 2027-01-05, fail 2027-02-01 -> do not use;
  SC-A3 erected 2027-02-03 every 7, pass 2027-02-03 -> due
  2027-02-10, due today; SC-A4 erected 2027-02-01 every 30,
  pass 2027-02-05 -> due 2027-03-07, in service. Live 4, in
  service 1, due today 1, overdue 1, do not use 1, never
  inspected 0, share 1/4 = 25.00%, oldest overdue SC-A1 due
  2027-01-27 at 14 days, standing inspections to as-of 4.
- Site B3496: SC-B1 erected 2027-02-08 every 7, none yet ->
  due 2027-02-15, never inspected; SC-B2 erected 2027-01-01,
  pass 2027-02-09 -> due 2027-02-16, in service; SC-B3
  withdrawn, counted apart, never overdue. Live 2, in service
  1, never inspected 1, withdrawn 1, share 1/2 = 50.00%,
  standing inspections to as-of 1.
- Site C3496: no scaffold, no live scaffold, share undefined.
- Site =D3496: SC-D1 erected 2027-02-15, after the as-of
  date, enters no live count; erected after as-of 1, no live
  scaffold then, share undefined.
Totals: sites 4, with live scaffold 2, no live scaffold 2,
live scaffolds 6, in service 2, due today 1, overdue 1, do
not use 1, never inspected 1, withdrawn 1, erected after
as-of 1, standing inspections 5.
CSV: header + 4 rows, asof in every row, formula site escaped.
Inspecting SC-A1 pass on 2027-02-10 from its screen moves the
board: overdue 0, in service 3, A's share 50.00%.
No as-of: no overdue counts; CSV without as-of refused by
name; a bad as-of named with no counts.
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
ASOF = "2027-02-10"


class ScaffoldBoard3496Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3496", "Site B3496", "Site C3496", "=D3496"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add("SC-A1", "1", "2027-01-01", "7")
        self.inspect("SC-A1", "2027-01-20", "pass", "Complete3496")
        self.inspect("SC-A1", "2027-02-15", "pass", "Complete again3496")
        self.add("SC-A2", "1", "2027-01-05", "10")
        self.inspect("SC-A2", "2027-02-01", "fail", "guardrail missing3496")
        self.add("SC-A3", "1", "2027-02-03", "7")
        self.inspect("SC-A3", "2027-02-03", "pass", "Complete3496")
        self.add("SC-A4", "1", "2027-02-01", "30")
        self.inspect("SC-A4", "2027-02-05", "pass", "Complete3496")
        self.add("SC-B1", "2", "2027-02-08", "7")
        self.add("SC-B2", "2", "2027-01-01", "7")
        self.inspect("SC-B2", "2027-02-09", "pass", "Complete3496")
        self.add("SC-B3", "2", "2027-01-02", "7")
        self.post_ok(
            f"/scaffolds/{self.pk('SC-B3')}",
            {
                "form": "withdraw",
                "reason": "Dismantled3496",
                "actor": "Ana3496",
                "event_date": "2027-02-01",
            },
        )
        self.add("SC-D1", "4", "2027-02-15", "7")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def pk(self, tag_id: str) -> int:
        return int(self.sql("SELECT id FROM scaffolds WHERE tag_id=?", (tag_id,))[0][0])

    def add(self, tag_id: str, site: str, erected: str, interval: str) -> None:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": site,
                "location": f"Elevation {tag_id}",
                "description": "Tube and coupler3496",
                "erected_date": erected,
                "competent_person": "Ana3496",
                "inspection_interval_days": interval,
                "notes": "",
            },
        )

    def inspect(self, tag_id: str, when: str, result: str, findings: str) -> None:
        self.post_ok(
            f"/scaffolds/{self.pk(tag_id)}",
            {
                "form": "inspect",
                "inspected_date": when,
                "competent_person": "Ana3496",
                "result": result,
                "findings": findings,
            },
        )

    def test_board_counts_csv_and_screen_move(self) -> None:
        board = self.get_ok(f"/scaffold-board?asof={ASOF}")
        for text in (
            "sites: 4",
            "with live scaffold: 2",
            "no live scaffold: 2",
            "live scaffolds: 6",
            "in service: 2",
            "due today: 1",
            "overdue: 1",
            "do not use: 1",
            "never inspected: 1",
            "withdrawn: 1",
            "erected after as-of: 1",
            "standing inspections: 5",
            "25.00%",
            "50.00%",
            "undefined",
            "SC-A1",
            "2027-01-27",
            "overdue 14 days",
            "no live scaffold",
        ):
            self.assertIn(text, board)
        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/scaffold-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]), rows)
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=D3496", by_site)
        a = by_site["Site A3496"]
        self.assertEqual(a[2:9], ["4", "1", "1", "1", "1", "0", "25.00%"])
        self.assertEqual(a[9:12], ["SC-A1", "2027-01-27", "14"])
        # Inspecting the overdue scaffold on the as-of day from
        # its screen moves the board.
        self.inspect("SC-A1", ASOF, "pass", "Repaired3496")
        board = self.get_ok(f"/scaffold-board?asof={ASOF}")
        self.assertIn("overdue: 0", board)
        self.assertIn("in service: 3", board)
        self.assertIn("standing inspections: 6", board)

    def test_no_asof_no_counts_and_bad_asof_named(self) -> None:
        board = self.get_ok("/scaffold-board")
        self.assertIn("Enter the as-of date", board)
        self.assertNotIn("overdue:", board)
        refused = self.get_ok("/scaffold-board.csv")
        self.assertIn("asof is empty", refused)
        bad = self.get_ok("/scaffold-board?asof=10-02-2027")
        self.assertIn("not a valid YYYY-MM-DD date", bad)
        self.assertNotIn("live scaffolds:", bad)
