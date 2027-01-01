"""Equipment kind board counts a respelled kind once.

Hand calculation first, as of 2027-02-10:
- "Harness 159000": EQ-A159000 at Site A159000, days/30, pass
  2027-01-20 by Mona 159000, due 2027-02-19, cleared.
- Same kind respelled "harness  159000": EQ-B159000 at
  Site B159000, days/30, pass 2026-12-20 by "mona  159000",
  due 2027-01-19, overdue.
- "Ladder159000": EQ-C159000 at Site A159000, days/30, pass
  2027-02-08 by Omar159000, cleared.
Expected: kinds 2 not 3, live 3, cleared 2, overdue 1,
cleared share 66.67%. Harness row live 2, cleared 1,
overdue 1, share 50.00%, 2 sites, 1 inspector, latest
EQ-A159000 2027-01-20 21 days before, oldest overdue
EQ-B159000 due 2027-01-19. CSV header + 2 rows, live sums
to 3, "Harness 159000" once. Recording a pass for
EQ-B159000 on 2027-02-09 by "MONA 159000" moves the board:
cleared 3, overdue 0, share 100.00%, kinds still 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_kind_board4053 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class EquipmentKindBoardRespelledWd159000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A159000", "Site B159000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.item("EQ-A159000", "Harness 159000", "Site A159000")
        self.item("EQ-B159000", "harness  159000", "Site B159000")
        self.item("EQ-C159000", "Ladder159000", "Site A159000")
        self.inspect("EQ-A159000", "2027-01-20", "Mona 159000")
        self.inspect("EQ-B159000", "2026-12-20", "mona  159000")
        self.inspect("EQ-C159000", "2027-02-08", "Omar159000")

    def pk(self, item_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id=?", (item_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def item(self, item_id: str, kind: str, site: str) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": kind,
                "description": f"Kit {item_id}",
                "site": site,
                "basis": "days",
                "interval_days": "30",
            },
        )

    def inspect(self, item_id: str, when: str, inspector: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/inspect",
            {
                "inspection_date": when,
                "inspector": inspector,
                "result": "pass",
                "notes": "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/equipment-kind-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_respelled_kind_counted_once(self) -> None:
        body = self.board()
        self.assertIn("kinds: 2", body)
        self.assertIn("live: 3", body)
        self.assertIn("cleared: 2", body)
        self.assertIn("cleared share: 66.67%", body)
        self.assertIn("overdue: 1", body)
        self.assertEqual(body.count("Harness 159000"), 1)
        self.assertIn("50.00%", body)
        self.assertIn("2 sites · 1 inspectors", body)
        self.assertIn("EQ-A159000 2027-01-20 21 days before", body)
        self.assertIn("EQ-B159000", body)
        self.assertIn("2027-01-19", body)
        status, _h, text = self.c.request(
            "GET", f"/equipment-kind-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(row[2]) for row in rows[1:]), 3)
        by_kind = {row[1]: row for row in rows[1:]}
        harness = by_kind["Harness 159000"]
        self.assertEqual(harness[2:5], ["2", "1", "1"])
        self.assertEqual(harness[5], "50.00%")
        self.assertEqual(harness[11:13], ["2", "1"])
        self.inspect("EQ-B159000", "2027-02-09", "MONA 159000")
        body = self.board()
        self.assertIn("kinds: 2", body)
        self.assertIn("cleared: 3", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("cleared share: 100.00%", body)


if __name__ == "__main__":
    unittest.main()
