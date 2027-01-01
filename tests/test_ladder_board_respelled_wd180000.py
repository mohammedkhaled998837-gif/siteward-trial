"""Ladder board counts a respelled site once.

Hand calculation first, as of 2027-02-10. Sites "Alpha 180000"
and "Beta180000" are recorded. L-A180000 at "Alpha 180000",
period 30 days, pass 2027-01-20, due 2027-02-19, cleared.
L-B180000 at the same site respelled "alpha  180000", period
7 days, pass 2027-01-27, due 2027-02-03, overdue 7 days.
L-C180000 at "Beta180000", period 30 days, pass 2027-02-08,
cleared. Expected: sites 2, not 3; live 3, cleared 2, overdue
1, cleared share 66.67%; Alpha row live 2, cleared 1, overdue
1, share 50.00%, oldest overdue L-B180000 due 2027-02-03,
overdue 7 days. CSV header + 2 rows, live summing to 3, and
"Alpha 180000" named once. Recording a pass for L-B180000 on
2027-02-10 on the ladder screen moves the board: cleared 3,
overdue 0, share 100.00%, sites still 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_ladder_board3542 import SITE

BOARD = "/ladder-board?asof=2027-02-10"


class LadderBoardRespelledWd180000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Alpha 180000", "Beta180000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.ladder("L-A180000", "Alpha 180000", "30")
        self.inspect("L-A180000", "2027-01-20")
        self.ladder("L-B180000", "alpha  180000", "7")
        self.inspect("L-B180000", "2027-01-27")
        self.ladder("L-C180000", "Beta180000", "30")
        self.inspect("L-C180000", "2027-02-08")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def pk(self, item_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id=?", (item_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def ladder(self, item_id: str, site: str, interval: str) -> None:
        self.post_ok(
            "/ladders",
            {
                "item_id": item_id,
                "description": f"ladder {item_id}",
                "site": site,
                "basis": "days",
                "interval_days": interval,
            },
        )

    def inspect(self, item_id: str, day: str) -> None:
        self.post_ok(
            f"/ladders/{self.pk(item_id)}/inspect",
            {
                "inspection_date": day,
                "inspector": "Mona180000",
                "result": "pass",
                "notes": "",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_site_counts_once(self) -> None:
        body = self.get_ok(BOARD)
        for needle in (
            "sites: 2",
            "live ladders: 3",
            "cleared: 2",
            "overdue: 1",
            "cleared share: 66.67%",
            "2 live · cleared 1 · overdue 1",
            "50.00%",
            "L-B180000 due 2027-02-03, overdue, 7 days",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Alpha 180000"), 1)
        rows = list(
            csv.reader(io.StringIO(self.get_ok("/ladder-board.csv?asof=2027-02-10")))
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(row[3]) for row in rows[1:]), 3)
        self.assertEqual([row[1] for row in rows[1:]].count("Alpha 180000"), 1)
        alpha = next(row for row in rows[1:] if row[1] == "Alpha 180000")
        self.assertEqual(alpha[3:6], ["2", "1", "1"])
        self.assertEqual(alpha[9], "50.00%")

        self.inspect("L-B180000", "2027-02-10")
        moved = self.get_ok(BOARD)
        for needle in ("sites: 2", "cleared: 3", "overdue: 0", "100.00%"):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
