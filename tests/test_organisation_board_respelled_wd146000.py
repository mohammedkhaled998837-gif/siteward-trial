"""Organisation board counts a respelled organisation once.

Hand calculation first, as of 2027-02-10:
- "Alpha 146000": VI-A146000 site1 visitor Ana 146000 host
  Host 146000 inductor Mona 146000 ack 2027-01-20 validity30
  through 2027-02-19 in date escorted.
- Same organisation respelled "alpha  146000": VI-B146000
  site2 visitor "ana  146000" host "host  146000" inductor
  "mona  146000" 2027-02-01 not acknowledged, pending
  waiting 9 days, unescorted.
- Beta146000: VI-C146000 site1 ack 2027-02-08 validity30
  in date escorted.
Expected: organisations 2 not 3, live 3, pending 1, in date
2, in-date share 66.67%, escorted 2, unescorted 1. Alpha row:
live 2, pending 1, in date 1, share 50.00%, visitors 1,
sites 2, hosts 1, inductors 1, latest VI-B146000 pending
9 days before, oldest pending waiting 9 days. CSV header +
2 rows, live sum 3, "Alpha 146000" once. Recording
VI-D146000 for "ALPHA 146000" ack 2027-02-09 moves the
board: live 4, in date 3, share 75.00%, organisations 2.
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


class OrganisationBoardRespelledWd146000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A146000", "Site B146000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Organisation Co146000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.record(
            "VI-A146000",
            1,
            "Ana 146000",
            "Alpha 146000",
            "Host 146000",
            "Mona 146000",
            "2027-01-20",
            True,
            "escorted",
        )
        self.record(
            "VI-B146000",
            2,
            "ana  146000",
            "alpha  146000",
            "host  146000",
            "mona  146000",
            "2027-02-01",
            False,
            "unescorted",
        )
        self.record(
            "VI-C146000",
            1,
            "Omar146000",
            "Beta146000",
            "Host 146000",
            "Mona 146000",
            "2027-02-08",
            True,
            "escorted",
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
        escort: str,
    ) -> None:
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
                "topics": "assembly point146000, PPE",
                "escort": escort,
                "acknowledgement": "acknowledged" if ack else "not_acknowledged",
                "ack_date": day if ack else "",
                "ack_method": "signed sheet" if ack else "",
                "validity_days": "30",
                "notes": "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/organisation-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_organisation_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "organisations: 2",
            "live inductions: 3",
            "pending acknowledgement: 1",
            "in date: 2",
            "in-date share: 66.67%",
            "escorted: 2",
            "unescorted: 1",
            (
                "2 live · 1 pending acknowledgement · 0 expired · "
                "0 expires today · 1 in date · 1 escorted · "
                "1 unescorted · 0 withdrawn · 0 after as-of · "
                "1 visitors · 2 sites · 1 hosts · 1 inductors"
            ),
            "50.00%",
            (
                "VI-B146000 pending acknowledgement on 2027-02-01, "
                "9 days before; oldest pending VI-B146000 waiting 9 days"
            ),
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Alpha 146000"), 1)
        status, _h, text = self.c.request("GET", f"/organisation-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Alpha 146000"), 1)
        alpha = next(r for r in rows[1:] if r[1] == "Alpha 146000")
        self.assertEqual(
            alpha[2:12], ["2", "1", "0", "0", "1", "1", "1", "0", "0", "50.00%"]
        )
        self.assertEqual(alpha[12:16], ["1", "2", "1", "1"])
        self.record(
            "VI-D146000",
            1,
            "Sara 146000",
            "ALPHA 146000",
            "Host 146000",
            "Mona 146000",
            "2027-02-09",
            True,
            "escorted",
        )
        moved = self.board()
        self.assertIn("organisations: 2", moved)
        self.assertIn("live inductions: 4", moved)
        self.assertIn("in date: 3", moved)
        self.assertIn("in-date share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
