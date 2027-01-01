"""Inductor board counts a respelled inductor once.

Hand calculation first, as of 2027-02-10:
- "Mona 144000" site A, VI-A144000 ack 2027-01-20 validity
  30 through 2027-02-19 in date; visitor "Ana 144000",
  host "Host 144000".
- "mona  144000" (double space) site B, VI-B144000
  2027-02-01 not acknowledged, pending 9 days; visitor
  "ana  144000", host "host  144000".
- Omar144000 site A, VI-C144000 ack 2027-02-08 validity 30
  in date.
Expected: inductors 2 (not 3), live 3, pending 1, expired 0,
expires today 0, in date 2, in-date share 66.67%, withdrawn
0, after as-of 0. Mona row: live 2, pending 1, in date 1,
share 50.00%, visitors 1, sites 2, hosts 1, latest
VI-B144000 pending acknowledgement 9 days before, oldest
pending VI-B144000 waiting 9 days. CSV header + 2 rows, live
sums to 3, "Mona 144000" once. Recording VI-D144000 by
"MONA 144000" ack 2027-02-09: live 4, in date 3, share
75.00%, inductors still 2.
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


class InductorBoardRespelledWd144000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A144000", "Site B144000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Inductor Co144000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.record(
            "VI-A144000",
            1,
            "Ana 144000",
            "Host 144000",
            "Mona 144000",
            "2027-01-20",
            True,
        )
        self.record(
            "VI-B144000",
            2,
            "ana  144000",
            "host  144000",
            "mona  144000",
            "2027-02-01",
            False,
        )
        self.record(
            "VI-C144000",
            1,
            "V3-144000",
            "H3-144000",
            "Omar144000",
            "2027-02-08",
            True,
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(
            status.startswith("303"),
            (
                path,
                status,
                body[body.find("class='err'") : body.find("class='err'") + 400],
            ),
        )
        return headers

    def record(self, induction_id, site_id, visitor, host, inductor, day, ack):
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": induction_id,
                "site_id": str(site_id),
                "visitor_name": visitor,
                "organisation": "Org144000",
                "host_name": host,
                "inductor": inductor,
                "induction_date": day,
                "topics": "assembly point144000, PPE",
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
            "expired: 0",
            "expires today: 0",
            "in date: 2",
            "in-date share: 66.67%",
            "withdrawn: 0",
            "after as-of: 0",
            (
                "2 live · 1 pending acknowledgement · 0 expired · "
                "0 expires today · 1 in date · 0 withdrawn · "
                "0 after as-of · 1 visitors · 2 sites · 1 hosts"
            ),
            "50.00%",
            (
                "VI-B144000 pending acknowledgement on 2027-02-01, "
                "9 days before; oldest pending VI-B144000 waiting 9 days"
            ),
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 144000"), 1)
        status, _h, text = self.c.request("GET", f"/inductor-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 144000"), 1)
        self.record(
            "VI-D144000",
            2,
            "V4-144000",
            "Host 144000",
            "MONA 144000",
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
