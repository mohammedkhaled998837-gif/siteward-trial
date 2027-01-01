"""Inductor board counts a respelled inductor once.

Hand calculation first, as of 2027-02-10:
- "Mona 143000" site A VI-A143000 ack 2027-01-20 val30 through
  2027-02-19 in date, visitor "Ana 143000", host "Host 143000".
- Same inductor respelled "mona  143000" site B VI-B143000
  2027-02-01 not acknowledged, pending 9 days, visitor
  "ana  143000", host "host  143000".
- Omar143000 VI-C143000 ack 2027-02-08 val30 in date.
Expected: inductors 2 not 3, live 3, pending 1, in date 2,
in-date share 66.67%. Mona row: live 2, pending 1, in date 1,
share 50.00%, visitors 1, sites 2, hosts 1, latest VI-B143000
pending acknowledgement, oldest pending VI-B143000.
CSV header + 2 rows, live column sums 3, "Mona 143000" once.
Recording VI-D143000 by "MONA 143000" ack 2027-02-09 moves the
board: live 4, in date 3, share 75.00%, inductors still 2.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class InductorBoardRespelledWd143000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A143000", "Site B143000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Inductor Co143000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.record(
            "VI-A143000",
            1,
            "Ana 143000",
            "Host 143000",
            "Mona 143000",
            "2027-01-20",
            True,
        )
        self.record(
            "VI-B143000",
            2,
            "ana  143000",
            "host  143000",
            "mona  143000",
            "2027-02-01",
            False,
        )
        self.record(
            "VI-C143000",
            1,
            "Ben 143000",
            "Host 143000",
            "Omar143000",
            "2027-02-08",
            True,
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def record(self, induction_id, site_id, visitor, host, inductor, day, ack):
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": induction_id,
                "site_id": str(site_id),
                "visitor_name": visitor,
                "organisation": "Org143000",
                "host_name": host,
                "inductor": inductor,
                "induction_date": day,
                "topics": "assembly point143000, PPE",
                "escort": "escorted",
                "acknowledgement": "acknowledged" if ack else "not_acknowledged",
                "ack_date": day if ack else "",
                "ack_method": "signed sheet" if ack else "",
                "validity_days": "30",
                "notes": "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/inductor-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_inductor_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "inductors: 2",
            "live inductions: 3",
            "pending acknowledgement: 1",
            "in date: 2",
            "in-date share: 66.67%",
            (
                "2 live · 1 pending acknowledgement · 0 expired · "
                "0 expires today · 1 in date · 0 withdrawn · "
                "0 after as-of · 1 visitors · 2 sites · 1 hosts"
            ),
            "50.00%",
            "VI-B143000",
            "9 days",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 143000"), 1)
        status, _h, text = self.c.request("GET", f"/inductor-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        live_col = rows[0].index("live_inductions")
        self.assertEqual(sum(int(r[live_col]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 143000"), 1)
        self.record(
            "VI-D143000",
            1,
            "Cid 143000",
            "Host 143000",
            "MONA 143000",
            "2027-02-09",
            True,
        )
        moved = self.board()
        self.assertIn("inductors: 2", moved)
        self.assertIn("live inductions: 4", moved)
        self.assertIn("in date: 3", moved)
        self.assertIn("in-date share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
