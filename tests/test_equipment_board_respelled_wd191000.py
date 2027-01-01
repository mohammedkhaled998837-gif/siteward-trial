"""Equipment board counts a respelled site once.

Hand calculation first, as of 2027-02-10. Site Alpha 191000 is
registered. EQ-A191000 at "Alpha 191000", days/30, pass
2027-01-20, due 2027-02-19, cleared. EQ-B191000 at the same
site respelled "alpha  191000", days/30, pass 2026-12-20, due
2027-01-19, overdue. EQ-C191000 at Beta191000, days/30, pass
2027-02-08, cleared. Expected: sites 2 not 3, live 3, cleared
2, cleared share 66.67%, overdue 1; the Alpha row live 2,
cleared 1, overdue 1, share 50.00%, oldest overdue EQ-B191000
due 2027-01-19. CSV header + 2 rows, live sums to 3, and
"Alpha 191000" appears once. Recording a pass for EQ-B191000
on 2027-02-09 on the equipment screen moves the board:
cleared 3, overdue 0, share 100.00%, sites still 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class EquipmentBoardRespelledWd191000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Alpha 191000", "Beta191000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eq Co191000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.item("EQ-A191000", "Alpha 191000")
        self.item("EQ-B191000", "alpha  191000")
        self.item("EQ-C191000", "Beta191000")
        self.inspect("EQ-A191000", "2027-01-20")
        self.inspect("EQ-B191000", "2026-12-20")
        self.inspect("EQ-C191000", "2027-02-08")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def pk(self, item_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id=?", (item_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def item(self, item_id: str, site: str) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": "harness",
                "description": f"Kit {item_id}",
                "site": site,
                "basis": "days",
                "interval_days": "30",
            },
        )

    def inspect(self, item_id: str, when: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/inspect",
            {
                "inspection_date": when,
                "inspector": "Pat191000",
                "result": "pass",
                "notes": "",
            },
        )

    def test_respelled_site_counted_once(self) -> None:
        status, _h, body = self.c.request("GET", f"/equipment-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        for needle in (
            "sites: 2",
            "live: 3",
            "cleared: 2",
            "cleared share: 66.67%",
            "overdue: 1",
            "50.00%",
            "EQ-B191000",
            "2027-01-19",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Alpha 191000"), 1)
        status, _h, text = self.c.request("GET", f"/equipment-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(row[2]) for row in rows[1:]), 3)
        self.assertEqual(text.count("Alpha 191000"), 1)
        by_site = {row[1]: row for row in rows[1:]}
        alpha = by_site["Alpha 191000"]
        self.assertEqual(alpha[2:5], ["2", "1", "1"])
        self.assertEqual(alpha[5], "50.00%")
        self.inspect("EQ-B191000", "2027-02-09")
        _status, _h, moved = self.c.request("GET", f"/equipment-board?asof={ASOF}")
        self.assertIn("sites: 2", moved)
        self.assertIn("cleared: 3", moved)
        self.assertIn("overdue: 0", moved)
        self.assertIn("cleared share: 100.00%", moved)


if __name__ == "__main__":
    unittest.main()
