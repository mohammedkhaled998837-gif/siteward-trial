"""Heat-plan checker board counts a respelled checker once.

Hand calculation first, as of 2027-02-10: "Mona 181000"
checked HP-A181000 all-ready 2027-01-20 at site A on shift
Day181000; the same checker respelled "mona  181000" checked
HP-B181000 with water not ready 2027-02-01 at site B on shift
day181000; Omar181000 checked HP-C181000 all-ready
2027-02-08 at site B. Expected: checkers 2 not 3, live 3,
all-ready 2, with gaps 1, water gaps 1, shade/rest/emergency
gaps 0, withdrawn 0, after as-of 0, all-ready share 66.67%.
Mona: live 2, all-ready 1, with gaps 1, share 50.00%, 2
sites, 1 shift, latest HP-B181000 gaps water, 9 days before.
CSV header + 2 rows, live sum 3, "Mona 181000" once.
Recording "MONA 181000" HP-D181000 all-ready 2027-02-09 moves
the board: live 4, all-ready 3, share 75.00%, checkers 2.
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


class HeatPlanCheckerBoardWd181000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A181000", "Site B181000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.check("HP-A181000", 1, "2027-01-20", "Day181000", "Mona 181000")
        self.check(
            "HP-B181000",
            2,
            "2027-02-01",
            "day181000",
            "mona  181000",
            water_status="not_ready",
            corrective_action="Refill181000",
        )
        self.check("HP-C181000", 2, "2027-02-08", "Day181000", "Omar181000")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def check(
        self, check_id: str, site_id: int, day: str, shift: str, by: str, **over: str
    ) -> None:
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

    def board(self) -> str:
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
            "rest gaps: 0",
            "emergency gaps: 0",
            "withdrawn: 0",
            "after as-of: 0",
            "all-ready share: 66.67%",
            "2 live · 1 all-ready · 1 with gaps",
            "50.00%",
            "2 sites · 1 shifts",
            "HP-B181000 on 2027-02-01 day181000, gaps: water, 9 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 181000"), 1)
        status, _h, text = self.c.request(
            "GET", f"/heat-plan-checker-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 181000"), 1)
        self.check("HP-D181000", 2, "2027-02-09", "Day181000", "MONA 181000")
        moved = self.board()
        self.assertIn("checkers: 2", moved)
        self.assertIn("live checks: 4", moved)
        self.assertIn("all-ready: 3", moved)
        self.assertIn("all-ready share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
