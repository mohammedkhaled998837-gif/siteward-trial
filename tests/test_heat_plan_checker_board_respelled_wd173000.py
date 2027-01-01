"""Heat-plan checker board counts a respelled checker once.

Hand calculation first, as of 2027-02-10:
- "Mona 173000": HP-A173000 site A 2027-01-20 shift
  "Day 173000" all ready.
- Same person respelled "mona  173000" (lower case, double
  space): HP-B173000 site B 2027-02-01 shift "day  173000"
  water not ready.
- Omar173000: HP-C173000 site A 2027-02-08 all ready.
One checker respelled is one checker, so checkers 2 not 3;
live 3, all-ready 2, with gaps 1, all-ready share 66.67%,
water gaps 1, shade/rest/emergency gaps 0. Mona row: 2 live,
1 all-ready, 1 with gaps, 50.00%, 2 sites, 1 shift (the
respelled shift counted once), latest HP-B173000 on
2027-02-01, gaps water, 9 days before. CSV: header + 2 rows,
live sums to 3, "Mona 173000" appears once. Recording
HP-D173000 by "MONA 173000" all ready on 2027-02-09 moves
the board: live 4, all-ready 3, share 75.00%, checkers
still 2, Mona 3 live.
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


class HeatPlanCheckerBoardRespelledWd173000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A173000", "Site B173000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.check("HP-A173000", 1, "2027-01-20", "Day 173000", "Mona 173000")
        self.check(
            "HP-B173000",
            2,
            "2027-02-01",
            "day  173000",
            "mona  173000",
            water_status="not_ready",
            corrective_action="Refill173000",
        )
        self.check("HP-C173000", 1, "2027-02-08", "Day 173000", "Omar173000")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def check(self, check_id, site_id, day, shift, by, **over):
        fields = {
            "check_id": check_id,
            "site_id": str(site_id),
            "check_date": day,
            "shift": shift,
            "checked_by": by,
            "water_status": "ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/heat-plan", fields)

    def board(self):
        status, _h, body = self.c.request(
            "GET", f"/heat-plan-checker-board?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_checker_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "checkers: 2",
            "live checks: 3",
            "all-ready: 2",
            "with gaps: 1",
            "water gaps: 1",
            "shade gaps: 0",
            "all-ready share: 66.67%",
            "Mona 173000",
            "2 live · 1 all-ready · 1 with gaps",
            "50.00%",
            "2 sites · 1 shifts",
            "HP-B173000",
            "9 days",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 173000"), 1)
        status, _h, text = self.c.request(
            "GET", f"/heat-plan-checker-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 173000"), 1)
        self.check("HP-D173000", 2, "2027-02-09", "Day 173000", "MONA 173000")
        moved = self.board()
        for needle in (
            "checkers: 2",
            "live checks: 4",
            "all-ready: 3",
            "all-ready share: 75.00%",
            "3 live · 2 all-ready · 1 with gaps",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
