"""Kit checker board counts a respelled checker once.

Hand calculation first, as of 2027-02-10: "Mona 167000" checks
FA-A167000 complete 2027-01-20 at site A; the same checker
respelled "mona  167000" checks FA-B167000 missing 2027-02-01
at site B; Omar167000 checks FA-A167000 complete 2027-02-08.
Checkers 2 not 3, live 3, complete 2, missing 1, complete
share 66.67%; Mona live 2, complete 1, missing 1, share
50.00%, kits 2, sites 2, latest FA-B167000 missing on
2027-02-01, 9 days before. CSV header + 2 rows, live sum 3,
"Mona 167000" once. Recording "MONA 167000" checking
FA-B167000 complete on 2027-02-09: live 4, complete 3,
share 75.00%, checkers still 2.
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


class KitCheckerBoardRespelledWd167000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A167000", "Site B167000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Checker Co167000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.kit("FA-A167000", 1)
        self.kit("FA-B167000", 2)
        self.record("FA-A167000", "2027-01-20", "Mona 167000", "complete")
        self.record("FA-B167000", "2027-02-01", "mona  167000", "missing")
        self.record("FA-A167000", "2027-02-08", "Omar167000", "complete")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def pk(self, kit_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM first_aid_kits WHERE kit_id='{kit_id}'")[0][0]
        )

    def kit(self, kit_id: str, site_id: int) -> None:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": str(site_id),
                "location": f"Cabin {kit_id}",
                "contents": "bandages; gauze",
                "responsible": "Lead167000",
                "placed_date": "2027-01-04",
                "check_interval_days": "7",
                "notes": "",
            },
        )

    def record(self, kit_id: str, day: str, checker: str, result: str) -> None:
        self.post_ok(
            f"/first-aid/{self.pk(kit_id)}",
            {
                "form": "check",
                "checked_date": day,
                "checked_by": checker,
                "result": result,
                "missing_items": "bandages" if result == "missing" else "",
                "notes": "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/kit-checker-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_checker_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "checkers: 2",
            "live checks: 3",
            "complete: 2",
            "missing: 1",
            "complete share: 66.67%",
            "2 live · 1 complete · 1 missing",
            "50.00%",
            "2 kits · 2 sites",
            "FA-B167000 missing on 2027-02-01, 9 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 167000"), 1)
        status, _h, text = self.c.request("GET", f"/kit-checker-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 167000"), 1)
        self.record("FA-B167000", "2027-02-09", "MONA 167000", "complete")
        moved = self.board()
        self.assertIn("checkers: 2", moved)
        self.assertIn("live checks: 4", moved)
        self.assertIn("complete: 3", moved)
        self.assertIn("complete share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
