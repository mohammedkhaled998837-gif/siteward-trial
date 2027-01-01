"""Tester board: a respelled tester is one tester.

Hand calculation first, as of 2027-02-10, today 2027-02-20:
"Mona 134000" tested GF-A134000 (Site A134000) pass
2027-01-20; the same tester respelled "mona  134000" tested
GF-B134000 (Site B134000) fail 2027-02-01; Omar134000 tested
GF-A134000 pass 2027-02-08. Expected: testers 2, live 3,
pass 2, fail 1, pass share 66.67%; Mona one row live 2 pass 1
fail 1, 50.00%, items 2, sites 2, latest GF-B134000 fail
2027-02-01, 9 days before. CSV header + 2 rows, live column
sums to 3, "Mona 134000" once. Recording "MONA 134000"
passing GF-B134000 on 2027-02-09: live 4, pass 3, share
75.00%, testers still 2.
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


class TesterBoardRespelledWd134000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A134000", "Site B134000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Tester Co134000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.item("GF-A134000", 1)
        self.item("GF-B134000", 2)
        self.record("GF-A134000", "2027-01-20", "Mona 134000", "pass")
        self.record("GF-B134000", "2027-02-01", "mona  134000", "fail")
        self.record("GF-A134000", "2027-02-08", "Omar134000", "pass")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def pk(self, item_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM gfci_items WHERE item_id='{item_id}'")[0][0]
        )

    def item(self, item_id: str, site_id: int) -> None:
        self.post_ok(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": str(site_id),
                "location": f"Cabin {item_id}",
                "description": f"Receptacle {item_id}",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Lead134000",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "",
            },
        )

    def record(self, item_id: str, day: str, tester: str, result: str) -> None:
        self.post_ok(
            f"/gfci/{self.pk(item_id)}",
            {
                "form": "test",
                "tested_date": day,
                "tested_by": tester,
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": result,
                "defect": "no trip134000" if result == "fail" else "",
                "notes": "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/tester-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_tester_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "testers: 2",
            "live tests: 3",
            "pass: 2",
            "fail: 1",
            "pass share: 66.67%",
            "Mona 134000",
            "2 live · 1 pass · 1 fail",
            "50.00%",
            "2 items · 2 sites",
            "GF-B134000 fail on 2027-02-01, 9 days before",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  134000", body)
        status, _h, text = self.c.request("GET", f"/tester-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 134000"), 1)
        self.record("GF-B134000", "2027-02-09", "MONA 134000", "pass")
        moved = self.board()
        self.assertIn("testers: 2", moved)
        self.assertIn("live tests: 4", moved)
        self.assertIn("pass: 3", moved)
        self.assertIn("pass share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
