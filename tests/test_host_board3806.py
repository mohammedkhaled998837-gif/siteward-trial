"""Host board: visitor entries per host at a date.

Hand calculation first (README, Visitors & contractors: no
federal rule sets a visitor log; 29 CFR 1926.21(b)(2) is the
instruction duty the gate log is built on, the expected
departure is entered per visit and no visit length is assumed,
so none is assumed here), as of 2027-02-10, read at the end of
the entered date:
- =Mona3806 <b>Lead</b>: V-3806 visitor at A in 2027-02-01,
  out the same day; C-3806 contractor at B in 2027-02-03,
  still on site (oldest on site, 7 days); V2-3806 at A in
  2027-02-05 withdrawn (apart); V3-3806 at A in 2027-02-15,
  after the date (apart). Live 2 (visitor 1, contractor 1),
  departed 1, on site 1, departed share 50.00%, sites 2.
- Omar3806: C2-3806 contractor at A in 2027-02-08, out
  2027-02-09. Live 1, departed 1, share 100.00%, nobody on
  site.
- Sara3806: V4-3806 at B in 2027-02-20 only, after the date.
  Live 0, share undefined, no live entry by then.
Totals: hosts 3, live entries 3, visitors 1, contractors 2,
departed 2, on site 1, departed share 66.67%, withdrawn 1,
after as-of 2. CSV header + 3 rows, asof in every row, formula
host escaped. Signing C-3806 out on the visitors screen
(departed 2027-02-09) moves the board: departed 3, on site 0,
share 100.00%.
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
MONA = "=Mona3806 <b>Lead</b>"


class HostBoard3806Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3806", "Site B3806"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Host Co3806",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        v1 = self.entry("V-3806", "visitor", 1, "2027-02-01", MONA, "Ana3806")
        self.sign_out(v1, "2027-02-01 16:00")
        self.still = self.entry(
            "C-3806", "contractor", 2, "2027-02-03", MONA, "Ben3806"
        )
        gone = self.entry("V2-3806", "visitor", 1, "2027-02-05", MONA, "Cid3806")
        self.post_ok(
            f"/visitors/{gone}",
            {
                "form": "withdraw",
                "reason": "duplicate3806",
                "actor": "Gate3806",
                "event_date": "2027-02-05",
            },
        )
        self.entry("V3-3806", "visitor", 1, "2027-02-15", MONA, "Dee3806")
        omar = self.entry(
            "C2-3806", "contractor", 1, "2027-02-08", "Omar3806", "Eli3806"
        )
        self.sign_out(omar, "2027-02-09 10:00")
        self.entry("V4-3806", "visitor", 2, "2027-02-20", "Sara3806", "Fay3806")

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

    def entry(self, entry_id, kind, site_id, day, host, person) -> int:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": str(site_id),
                "person_name": person,
                "kind": kind,
                "company": "GateCo3806",
                "host": host,
                "purpose": "Visit3806",
                "entry_at": f"{day} 09:00",
                "expected_departure": f"{day} 17:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina3806",
                "notes": "",
            },
        )
        return int(
            self.sql(f"SELECT id FROM visitor_entries WHERE entry_id='{entry_id}'")[0][
                0
            ]
        )

    def sign_out(self, pk: int, departed_at: str) -> None:
        self.post_ok(
            f"/visitors/{pk}",
            {"form": "sign_out", "departed_at": departed_at, "actor": "Gate3806"},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/host-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Host board",
            "hosts: 3",
            "live entries: 3",
            "visitors: 1",
            "contractors: 2",
            "departed: 2",
            "on site: 1",
            "withdrawn: 1",
            "after as-of: 2",
            "departed share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;Lead&lt;/b&gt;",
            "C-3806",
            "7 days",
            "nobody on site",
            "no live entry by then",
            "/host-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/host-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3806", text)
        self.sign_out(self.still, "2027-02-09 10:00")
        moved = self.board()
        self.assertIn("departed: 3", moved)
        self.assertIn("on site: 0", moved)
        self.assertIn("departed share: 100.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("departed share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live entries:", bad)
        _status, _h, text = self.c.request("GET", "/host-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
