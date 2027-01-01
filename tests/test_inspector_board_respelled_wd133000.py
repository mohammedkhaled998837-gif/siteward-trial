"""Inspector board: a respelled inspector is one inspector.

Hand calculation first, as of 2027-02-10 with today 2027-02-20.
EQ-A133000 on Site A133000, EQ-B133000 on Site B133000.
- "Mona 133000" inspected EQ-A133000 pass 2027-01-20; the same
  inspector respelled "mona  133000" inspected EQ-B133000 fail
  2027-02-01. One row: live 2, pass 1, fail 1, pass share
  50.00%, items 2, sites 2, latest EQ-B133000 fail 2027-02-01,
  9 days before.
- Omar133000 inspected EQ-A133000 pass 2027-02-08: live 1,
  share 100.00%.
Totals: inspectors 2 (not 3), live inspections 3, pass 2,
fail 1, pass share 66.67%. CSV header + 2 rows, live column
sums to 3, "Mona 133000" named once. Recording "MONA 133000"
passing EQ-B133000 on 2027-02-09 on the equipment screen moves
the board: live 4, pass 3, pass share 75.00%, inspectors
still 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class InspectorBoardRespelledWd133000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A133000", "Site B133000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.item("EQ-A133000", "Site A133000")
        self.item("EQ-B133000", "Site B133000")
        self.inspect("EQ-A133000", "2027-01-20", "Mona 133000", "pass")
        self.inspect("EQ-B133000", "2027-02-01", "mona  133000", "fail")
        self.inspect("EQ-A133000", "2027-02-08", "Omar133000", "pass")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def item(self, item_id: str, site: str) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": "harness",
                "description": "kit133000",
                "site": site,
                "basis": "days",
                "interval_days": "30",
            },
        )

    def pk(self, item_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id=?", (item_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def inspect(self, item_id: str, when: str, inspector: str, result: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/inspect",
            {
                "inspection_date": when,
                "inspector": inspector,
                "result": result,
                "notes": "defect133000" if result == "fail" else "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/inspector-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_inspector_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "inspectors: 2",
            "live inspections: 3",
            "pass: 2",
            "fail: 1",
            "pass share: 66.67%",
            "Mona 133000",
            "2 live · 1 pass · 1 fail",
            "50.00%",
            "2 items · 2 sites",
            "EQ-B133000 fail 2027-02-01, 9 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 133000"), 1)
        status, _h, text = self.c.request("GET", f"/inspector-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 133000"), 1)
        self.inspect("EQ-B133000", "2027-02-09", "MONA 133000", "pass")
        moved = self.board()
        self.assertIn("inspectors: 2", moved)
        self.assertIn("live inspections: 4", moved)
        self.assertIn("pass share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
