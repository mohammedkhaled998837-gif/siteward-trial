"""Inductor board: visitor inductions per inductor.

Hand calculation first (README, Visitor inductions / Induction
board: 29 CFR 1926.21(b)(2) instruction duty; no validity
period, inductor quota, or share target is assumed), as of
2027-02-10:
- =Mona3923 <b>lead</b>: VI-A1 site1 ack 2027-01-20 val30
  through 2027-02-19 in date; VI-B1 site2 2027-02-01 not ack
  pending waiting 9 days; VI-C1 withdrawn; VI-A2 2027-02-15
  after. Live 2, pending 1, in date 1, share 50.00%,
  visitors 2, sites 2, hosts 2, latest VI-B1 pending
  acknowledgement 9 days before, oldest pending VI-B1.
- Omar3923: VI-A3 ack 2027-01-10 val31 through 2027-02-10
  expires today; VI-B2 ack 2027-02-08 val30 in date. Live 2,
  expires today 1, in date 1, share 100.00%, latest VI-B2
  in date 2 days before.
- Sara3923: VI-B3 2027-02-20 only, after. Live 0, share
  undefined, no live induction by then.
Totals: inductors 3, live 4, pending acknowledgement 1,
expired 0, expires today 1, in date 2, in-date share 75.00%,
withdrawn 1, after as-of 2.
CSV header + 3 rows, asof in every row, formula inductor
escaped. Recording VI-A4 by Sara3923 ack 2027-02-09 moves the
board: live 5, in date 3, in-date share 80.00%.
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
MONA = "=Mona3923 <b>lead</b>"


class InductorBoard3923Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3923", "Site B3923"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Inductor Co3923",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.record(
            "VI-A1-3923", 1, "V1-3923", "H1-3923", MONA, "2027-01-20", True, "30"
        )
        self.record(
            "VI-B1-3923", 2, "V2-3923", "H2-3923", MONA, "2027-02-01", False, "30"
        )
        gone = self.record(
            "VI-C1-3923", 1, "V3-3923", "H1-3923", MONA, "2027-01-05", True, "10"
        )
        self.post_ok(
            f"/visitor-inductions/{gone}",
            {
                "form": "withdraw",
                "reason": "wrong visitor3923",
                "actor": "Lead3923",
                "event_date": "2027-01-06",
            },
        )
        self.record(
            "VI-A2-3923", 1, "V4-3923", "H1-3923", MONA, "2027-02-15", True, "30"
        )
        self.record(
            "VI-A3-3923", 1, "V5-3923", "H3-3923", "Omar3923", "2027-01-10", True, "31"
        )
        self.record(
            "VI-B2-3923", 2, "V6-3923", "H2-3923", "Omar3923", "2027-02-08", True, "30"
        )
        self.record(
            "VI-B3-3923", 2, "V7-3923", "H2-3923", "Sara3923", "2027-02-20", True, "30"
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

    def record(
        self,
        induction_id: str,
        site_id: int,
        visitor: str,
        host: str,
        inductor: str,
        day: str,
        ack: bool,
        validity: str,
    ) -> int:
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": induction_id,
                "site_id": str(site_id),
                "visitor_name": visitor,
                "organisation": "Org3923",
                "host_name": host,
                "inductor": inductor,
                "induction_date": day,
                "topics": "assembly point3923, PPE",
                "escort": "escorted",
                "acknowledgement": "acknowledged" if ack else "not_acknowledged",
                "ack_date": day if ack else "",
                "ack_method": "signed sheet" if ack else "",
                "validity_days": validity,
                "notes": "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM visitor_inductions")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/inductor-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Inductor board",
            "inductors: 3",
            "live inductions: 4",
            "pending acknowledgement: 1",
            "expired: 0",
            "expires today: 1",
            "in date: 2",
            "in-date share: 75.00%",
            "withdrawn: 1",
            "after as-of: 2",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "VI-B1-3923",
            "9 days",
            "VI-B2-3923",
            "no live induction by then",
            "/inductor-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/inductor-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3923", text)
        self.record(
            "VI-A4-3923", 1, "V8-3923", "H1-3923", "Sara3923", "2027-02-09", True, "30"
        )
        moved = self.board()
        self.assertIn("live inductions: 5", moved)
        self.assertIn("in date: 3", moved)
        self.assertIn("in-date share: 80.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("in-date share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live inductions:", bad)
        _status, _h, text = self.c.request("GET", "/inductor-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
