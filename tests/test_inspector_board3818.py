"""Inspector board: equipment inspections per inspector at a date.

Hand calculation first (README, Equipment inspections:
1926.20(b)(2) frequent and regular inspections by designated
competent persons; no inspection quota or pass-rate target is
prescribed, so none is assumed and the inspector name is read as
recorded), as of 2027-02-10 with today 2027-02-20. Items
EQ-A3818 and EQ-C3818 on site A, EQ-B3818 on site B.
- =Mona3818 <b>lead</b>: EQ-A pass 2027-01-20, EQ-B fail
  2027-02-01, EQ-C pass 2027-02-05 voided, EQ-A pass
  2027-02-15 after the date. Live 2, pass 1, fail 1, pass
  share 50.00%, items 2, sites 2, latest live EQ-B3818 fail
  2027-02-01, 9 days before.
- Omar3818: EQ-C pass 2027-02-03, EQ-A pass 2027-02-08.
  Live 2, pass 2, share 100.00%, items 2, sites 1, latest
  EQ-A3818 pass, 2 days before.
- Sara3818: EQ-B pass 2027-02-15 only, after the date. Live 0,
  share undefined, no live inspection by then.
Totals: inspectors 3, live inspections 4, pass 3, fail 1, pass
share 75.00%, voided 1, after as-of 2. CSV header + 3 rows,
asof in every row, formula inspector escaped. Recording an
Omar3818 fail on EQ-B3818 dated 2027-02-09 on the equipment
screen moves the board: live 5, pass share 60.00%.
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
MONA = "=Mona3818 <b>lead</b>"


class InspectorBoard3818Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3818", "Site B3818"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.item("EQ-A3818", "Site A3818")
        self.item("EQ-B3818", "Site B3818")
        self.item("EQ-C3818", "Site A3818")
        self.inspect("EQ-A3818", "2027-01-20", MONA, "pass")
        self.inspect("EQ-B3818", "2027-02-01", MONA, "fail")
        self.inspect("EQ-C3818", "2027-02-05", MONA, "pass")
        self.inspect("EQ-A3818", "2027-02-15", MONA, "pass")
        self.inspect("EQ-C3818", "2027-02-03", "Omar3818", "pass")
        self.inspect("EQ-A3818", "2027-02-08", "Omar3818", "pass")
        self.inspect("EQ-B3818", "2027-02-15", "Sara3818", "pass")
        conn = sqlite3.connect(self.db)
        void_pk = conn.execute(
            "SELECT i.id FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id "
            "WHERE e.item_id='EQ-C3818' AND i.inspector=?",
            (MONA,),
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/equipment/inspection/{void_pk}/void",
            {"reason": "Wrong item3818"},
        )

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
                "description": "kit3818",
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
                "notes": "defect3818" if result == "fail" else "",
            },
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/inspector-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Inspector board",
            "inspectors: 3",
            "live inspections: 4",
            "pass: 3",
            "fail: 1",
            "voided: 1",
            "after as-of: 2",
            "pass share: 75.00%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "EQ-B3818",
            "9 days",
            "EQ-A3818",
            "2 days",
            "no live inspection by then",
            "/inspector-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/inspector-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3818", text)
        self.inspect("EQ-B3818", "2027-02-09", "Omar3818", "fail")
        moved = self.board()
        self.assertIn("live inspections: 5", moved)
        self.assertIn("pass share: 60.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("pass share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live inspections:", bad)
        _status, _h, text = self.c.request("GET", "/inspector-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
