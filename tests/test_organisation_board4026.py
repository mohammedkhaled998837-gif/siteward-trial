"""Organisation board: visitor inductions per organisation.

Hand calculation first (README, Visitor inductions: 29 CFR
1926.21(b)(2) instruction duty; no validity period,
organisation quota, or share target is assumed), as of
2027-02-10:
- =Alpha4026 <b>sub</b>: VI-A1 site1 ack 2027-01-20 val30
  through 2027-02-19 in date escorted; VI-B1 site2
  2027-02-01 not ack pending waiting 9 days unescorted;
  VI-C1 withdrawn; VI-A2 2027-02-15 after. Live 2, pending
  1, in date 1, share 50.00%, escorted 1, unescorted 1,
  visitors 2, sites 2, hosts 2, inductors 2, latest VI-B1
  pending acknowledgement 9 days before, oldest pending
  VI-B1 waiting 9 days.
- Beta4026: VI-A5 ack 2027-01-01 val10 through 2027-01-11
  expired unescorted; VI-A3 ack 2027-01-10 val31 through
  2027-02-10 expires today escorted; VI-B2 ack 2027-02-08
  val30 in date escorted. Live 3, expired 1, expires today
  1, in date 1, share 66.67%, escorted 2, unescorted 1,
  visitors 3, sites 2, latest VI-B2 in date 2 days before.
- Gamma4026: VI-B3 2027-02-20 only, after. Live 0, share
  undefined, no live induction by then.
Totals: organisations 3, live 5, pending acknowledgement 1,
expired 1, expires today 1, in date 2, in-date share
60.00%, escorted 3, unescorted 2, withdrawn 1, after 2.
CSV header + 3 rows, asof in every row, formula organisation
escaped. Recording VI-A4 for Gamma4026 ack 2027-02-09 moves
the board: live 6, in date 3, in-date share 66.67%.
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
ALPHA = "=Alpha4026 <b>sub</b>"


class OrganisationBoard4026Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A4026", "Site B4026"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Organisation Co4026",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.record(
            "VI-A1-4026",
            1,
            "V1-4026",
            ALPHA,
            "H1-4026",
            "I1-4026",
            "2027-01-20",
            True,
            "30",
            "escorted",
        )
        self.record(
            "VI-B1-4026",
            2,
            "V2-4026",
            ALPHA,
            "H2-4026",
            "I2-4026",
            "2027-02-01",
            False,
            "30",
            "unescorted",
        )
        gone = self.record(
            "VI-C1-4026",
            1,
            "V3-4026",
            ALPHA,
            "H1-4026",
            "I1-4026",
            "2027-01-05",
            True,
            "10",
            "escorted",
        )
        self.post_ok(
            f"/visitor-inductions/{gone}",
            {
                "form": "withdraw",
                "reason": "wrong visitor4026",
                "actor": "Lead4026",
                "event_date": "2027-01-06",
            },
        )
        self.record(
            "VI-A2-4026",
            1,
            "V4-4026",
            ALPHA,
            "H1-4026",
            "I1-4026",
            "2027-02-15",
            True,
            "30",
            "escorted",
        )
        self.record(
            "VI-A5-4026",
            1,
            "V5-4026",
            "Beta4026",
            "H3-4026",
            "I1-4026",
            "2027-01-01",
            True,
            "10",
            "unescorted",
        )
        self.record(
            "VI-A3-4026",
            1,
            "V6-4026",
            "Beta4026",
            "H3-4026",
            "I2-4026",
            "2027-01-10",
            True,
            "31",
            "escorted",
        )
        self.record(
            "VI-B2-4026",
            2,
            "V7-4026",
            "Beta4026",
            "H2-4026",
            "I2-4026",
            "2027-02-08",
            True,
            "30",
            "escorted",
        )
        self.record(
            "VI-B3-4026",
            2,
            "V8-4026",
            "Gamma4026",
            "H2-4026",
            "I2-4026",
            "2027-02-20",
            True,
            "30",
            "escorted",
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
        organisation: str,
        host: str,
        inductor: str,
        day: str,
        ack: bool,
        validity: str,
        escort: str,
    ) -> int:
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": induction_id,
                "site_id": str(site_id),
                "visitor_name": visitor,
                "organisation": organisation,
                "host_name": host,
                "inductor": inductor,
                "induction_date": day,
                "topics": "assembly point4026, PPE",
                "escort": escort,
                "acknowledgement": "acknowledged" if ack else "not_acknowledged",
                "ack_date": day if ack else "",
                "ack_method": "signed sheet" if ack else "",
                "validity_days": validity,
                "notes": "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM visitor_inductions")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/organisation-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Organisation board",
            "organisations: 3",
            "live inductions: 5",
            "pending acknowledgement: 1",
            "expired: 1",
            "expires today: 1",
            "in date: 2",
            "in-date share: 60.00%",
            "escorted: 3",
            "unescorted: 2",
            "withdrawn: 1",
            "after as-of: 2",
            "50.00%",
            "66.67%",
            "undefined",
            "&lt;b&gt;sub&lt;/b&gt;",
            "VI-B1-4026",
            "9 days",
            "VI-B2-4026",
            "no live induction by then",
            "/organisation-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/organisation-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Alpha4026", text)
        self.record(
            "VI-A4-4026",
            1,
            "V9-4026",
            "Gamma4026",
            "H1-4026",
            "I1-4026",
            "2027-02-09",
            True,
            "30",
            "escorted",
        )
        moved = self.board()
        self.assertIn("live inductions: 6", moved)
        self.assertIn("in date: 3", moved)
        self.assertIn("in-date share: 66.67%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("in-date share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live inductions:", bad)
        _status, _h, text = self.c.request("GET", "/organisation-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
