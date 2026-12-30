"""Induction confirmer board: gate entries per confirmer.

Hand calculation first (README, Visitors & contractors: no
federal rule sets a visitor log or an induction form;
29 CFR 1926.21(b)(2) is the instruction duty the gate log is
built on, induction not confirmed is refused by name, and no
confirmer quota or departed-share target is assumed), as of
2027-02-10, read at the end of the entered date:
- =Mona4022 <b>gate</b> confirmed: VA-4022 site A host
  HostA4022 entered 2027-02-03, out that day; VB-4022 site B
  host HostB4022 entered 2027-02-06, still on site; VC-4022
  entered 2027-02-15, after as-of. Live 2, departed 1, still
  on site 1, share 50.00%, sites 2, hosts 2, people 2, latest
  VB-4022 entered 2027-02-06, 4 days before.
- Omar4022 confirmed: VD-4022 site B entered 2027-02-09, out
  that day; VG-4022 entered 2027-02-05 then withdrawn, apart.
  Live 1, share 100.00%, withdrawn 1, latest 1 days before.
- Sara4022 confirmed: VE-4022 entered 2027-02-20 only, after
  as-of. Live 0, share undefined, no live entry.
Totals: confirmers 3, live entries 3, departed 2, still on
site 1, withdrawn 1, after as-of 2, departed share 66.67%.
CSV header + 3 rows, asof in every row, formula name escaped.
Signing VB-4022 out 2027-02-09 from its screen moves the
board: departed 3, still on site 0, share 100.00%.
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
MONA = "=Mona4022 <b>gate</b>"


class InductionConfirmerBoard4022Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A4022", "Site B4022"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.sign_out(
            self.entry("VA-4022", 1, "2027-02-03", "HostA4022", "Ana4022", MONA),
            "2027-02-03 16:00",
        )
        self.still = self.entry(
            "VB-4022", 2, "2027-02-06", "HostB4022", "Ben4022", MONA
        )
        self.entry("VC-4022", 1, "2027-02-15", "HostA4022", "Cid4022", MONA)
        self.sign_out(
            self.entry("VD-4022", 2, "2027-02-09", "HostB4022", "Dee4022", "Omar4022"),
            "2027-02-09 17:00",
        )
        self.entry("VE-4022", 1, "2027-02-20", "HostA4022", "Eli4022", "Sara4022")
        gone = self.entry(
            "VG-4022", 1, "2027-02-05", "HostA4022", "Gil4022", "Omar4022"
        )
        self.post_ok(
            f"/visitors/{gone}",
            {
                "form": "withdraw",
                "reason": "duplicate4022",
                "actor": "Manager4022",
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
        self,
        entry_id: str,
        site_id: int,
        day: str,
        host: str,
        person: str,
        confirmer: str,
    ) -> int:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": str(site_id),
                "person_name": person,
                "kind": "visitor",
                "company": "GateCo4022",
                "host": host,
                "purpose": "Visit4022",
                "entry_at": f"{day} 09:00",
                "expected_departure": f"{day} 17:00",
                "induction_confirmed": "yes",
                "induction_by": confirmer,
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
            {"form": "sign_out", "departed_at": departed_at, "actor": "Gate4022"},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/induction-confirmer-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Induction confirmer board",
            "confirmers: 3",
            "live entries: 3",
            "departed: 2",
            "still on site: 1",
            "withdrawn: 1",
            "after as-of: 2",
            "departed share: 66.67%",
            (
                "2 live · 1 departed · 1 still on site"
                " · 0 withdrawn · 1 after as-of · 2 sites · 2 hosts"
                " · 2 people"
            ),
            "50.00%",
            "VB-4022 entered 2027-02-06, 4 days before",
            "100.00%",
            "VD-4022 entered 2027-02-09, 1 days before",
            "undefined",
            "no live entry by then",
            "&lt;b&gt;gate&lt;/b&gt;",
            "/induction-confirmer-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>gate</b>", body)

        status, _h, text = self.c.request(
            "GET", f"/induction-confirmer-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        mona = [row for row in rows[1:] if "Mona4022" in row[1]]
        self.assertEqual(len(mona), 1)
        self.assertTrue(mona[0][1].startswith("'="), mona[0][1])

        # No as-of: share undefined, CSV refused by name; a bad
        # date is named with no counts.
        self.assertIn("departed share: undefined", self.board(""))
        status, _h, text = self.c.request("GET", "/induction-confirmer-board.csv")
        self.assertIn("asof is empty", str(text))
        bad = self.board("?asof=10-02-2027")
        self.assertIn("not a valid YYYY-MM-DD date", bad)
        self.assertNotIn("confirmers:", bad)

        # Signing VB-4022 out from its screen moves the board.
        self.sign_out(self.still, "2027-02-09 16:00")
        body = self.board()
        for needle in (
            "departed: 3",
            "still on site: 0",
            "departed share: 100.00%",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
