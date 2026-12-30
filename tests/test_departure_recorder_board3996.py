"""Departure recorder board: sign-outs per recorder as recorded.

Hand calculation first (README, Visitors & contractors: no
federal rule sets a visitor log; 29 CFR 1926.21(b)(2) is the
instruction duty the gate log is built on, the expected
departure is entered per visit and no visit length is assumed,
so none is assumed here), as of 2027-02-10, read at the end of
the entered date:
- =Mona3996 <b>gate</b>: VA-3996 site A host HostA3996 expected
  2027-02-03 17:00 out 2027-02-03 16:00 on/before; VB-3996
  site B host HostB3996 expected 2027-02-06 17:00 out
  2027-02-06 18:30 after expected; VC-3996 out 2027-02-15,
  after as-of. Live 2, on/before 1, after expected 1, share
  50.00%, sites 2, hosts 2, people 2, latest VB-3996 departed
  2027-02-06 expected 2027-02-06 17:00, 4 days before.
- Omar3996: VD-3996 site B expected 2027-02-09 17:00 out
  2027-02-09 17:00 on/before; VG-3996 out 2027-02-05 then
  withdrawn, apart. Live 1, share 100.00%, withdrawn 1,
  latest 1 days before.
- Sara3996: VE-3996 out 2027-02-20 only, after as-of. Live 0,
  share undefined, no live departure.
Totals: recorders 3, live departures 3, on/before expected 2,
after expected 1, withdrawn 1, after as-of 2, on-time share
66.67%. CSV header + 3 rows, asof in every row, formula name
escaped. Signing VF-3996 (expected 2027-02-09 17:00) out
2027-02-09 16:00 by Sara3996 from its screen moves the board:
live 4, on/before 3, share 75.00%, Sara live 1 at 100.00%.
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
MONA = "=Mona3996 <b>gate</b>"


class DepartureRecorderBoard3996Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3996", "Site B3996"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.sign_out(
            self.entry("VA-3996", 1, "2027-02-03", "HostA3996", "Ana3996"),
            "2027-02-03 16:00",
            MONA,
        )
        self.sign_out(
            self.entry("VB-3996", 2, "2027-02-06", "HostB3996", "Ben3996"),
            "2027-02-06 18:30",
            MONA,
        )
        self.sign_out(
            self.entry("VC-3996", 1, "2027-02-15", "HostA3996", "Cid3996"),
            "2027-02-15 16:00",
            MONA,
        )
        self.sign_out(
            self.entry("VD-3996", 2, "2027-02-09", "HostB3996", "Dee3996"),
            "2027-02-09 17:00",
            "Omar3996",
        )
        self.sign_out(
            self.entry("VE-3996", 1, "2027-02-20", "HostA3996", "Eli3996"),
            "2027-02-20 16:00",
            "Sara3996",
        )
        self.still = self.entry("VF-3996", 1, "2027-02-09", "HostA3996", "Fay3996")
        gone = self.entry("VG-3996", 1, "2027-02-05", "HostA3996", "Gil3996")
        self.sign_out(gone, "2027-02-05 16:00", "Omar3996")
        self.post_ok(
            f"/visitors/{gone}",
            {
                "form": "withdraw",
                "reason": "duplicate3996",
                "actor": "Manager3996",
                "event_date": "2027-02-07",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def entry(
        self, entry_id: str, site_id: int, day: str, host: str, person: str
    ) -> int:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": str(site_id),
                "person_name": person,
                "kind": "visitor",
                "company": "GateCo3996",
                "host": host,
                "purpose": "Visit3996",
                "entry_at": f"{day} 09:00",
                "expected_departure": f"{day} 17:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina3996",
                "notes": "",
            },
        )
        return int(
            self.sql(f"SELECT id FROM visitor_entries WHERE entry_id='{entry_id}'")[0][
                0
            ]
        )

    def sign_out(self, pk: int, departed_at: str, actor: str) -> None:
        self.post_ok(
            f"/visitors/{pk}",
            {"form": "sign_out", "departed_at": departed_at, "actor": actor},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/departure-recorder-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Departure recorder board",
            "recorders: 3",
            "live departures: 3",
            "on/before expected: 2",
            "after expected: 1",
            "withdrawn: 1",
            "after as-of: 2",
            "on-time share: 66.67%",
            (
                "2 live · 1 on/before expected · 1 after expected"
                " · 0 withdrawn · 1 after as-of · 2 sites · 2 hosts"
                " · 2 people"
            ),
            "50.00%",
            "VB-3996 departed 2027-02-06 expected 2027-02-06 17:00, 4 days before",
            "100.00%",
            "VD-3996 departed 2027-02-09 expected 2027-02-09 17:00, 1 days before",
            "undefined",
            "no live departure by then",
            "&lt;b&gt;gate&lt;/b&gt;",
            "/departure-recorder-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>gate</b>", body)

        status, _h, text = self.c.request(
            "GET", f"/departure-recorder-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        mona = [row for row in rows[1:] if "Mona3996" in row[1]]
        self.assertEqual(len(mona), 1)
        self.assertTrue(mona[0][1].startswith("'="), mona[0][1])

        # No as-of: share undefined, CSV refused by name; a bad
        # date is named with no counts.
        self.assertIn("on-time share: undefined", self.board(""))
        status, _h, text = self.c.request("GET", "/departure-recorder-board.csv")
        self.assertIn("asof is empty", str(text))
        bad = self.board("?asof=10-02-2027")
        self.assertIn("not a valid YYYY-MM-DD date", bad)
        self.assertNotIn("recorders:", bad)

        # Signing VF-3996 out from its screen moves the board.
        self.sign_out(self.still, "2027-02-09 16:00", "Sara3996")
        body = self.board()
        for needle in (
            "live departures: 4",
            "on/before expected: 3",
            "on-time share: 75.00%",
            "VF-3996 departed 2027-02-09 expected 2027-02-09 17:00, 1 days before",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
