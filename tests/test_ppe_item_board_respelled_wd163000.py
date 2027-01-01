"""PPE item board counts a respelled item once.

Hand calculation first, as of 2027-02-10: item
"Gloves 163000" G-A163000 Ana163000 site A issued
2027-01-20 +30 due 2027-02-19 in date, issuer
"Store 163000", spec "Size M163000"; same item respelled
"gloves  163000" G-B163000 Ben163000 site B issued
2027-01-01 +30 due 2027-01-31 overdue, issuer
"store  163000", spec "size  m163000"; Mask163000
M163000 Ana163000 site A issued 2027-02-08 +30 due
2027-03-10 in date. Expected: items 2 not 3, live 3,
overdue 1, due today 0, in date 2, not-overdue share
66.67%; Gloves row live 2, overdue 1, in date 1, share
50.00%, workers 2, sites 2, issuers 1, specifications 1,
latest G-A163000 in date 21 days before, oldest overdue
due 2027-01-31. CSV header + 2 rows, live sum 3,
"gloves  163000" (first spelling by issued date) once. Issuing "GLOVES 163000" G-C163000
Cleo163000 2027-02-09 +30 from the PPE screen: items 2,
live 4, in date 3, share 75.00%.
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


class PpeItemBoardRespelledWd163000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A163000", "Site B163000"):
            self.post_ok("/sites", {"name": name, **SITE})
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,?)",
            [
                ("W163000-A", "Ana163000", 1),
                ("W163000-B", "Ben163000", 2),
                ("W163000-C", "Cleo163000", 1),
            ],
        )
        conn.commit()
        conn.close()
        self.issue(
            "G-A163000",
            "W163000-A",
            "Gloves 163000",
            "Size M163000",
            "2027-01-20",
            "Store 163000",
        )
        self.issue(
            "G-B163000",
            "W163000-B",
            "gloves  163000",
            "size  m163000",
            "2027-01-01",
            "store  163000",
        )
        self.issue(
            "M163000",
            "W163000-A",
            "Mask163000",
            "Half163000",
            "2027-02-08",
            "Store 163000",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def issue(
        self,
        issue_id: str,
        worker: str,
        item: str,
        spec: str,
        issued: str,
        issuer: str,
    ) -> None:
        self.post_ok(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": worker,
                "item": item,
                "specification": spec,
                "issued_date": issued,
                "issued_by": issuer,
                "replacement_interval_days": "30",
                "notes": "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/ppe-item-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_item_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "items: 2",
            "live issues: 3",
            "overdue: 1",
            "due today: 0",
            "in date: 2",
            "not-overdue share: 66.67%",
            "2 live · 1 overdue · 0 due today · 1 in date",
            "50.00%",
            "2 workers · 2 sites · 1 issuers · 1 specifications",
            "G-A163000 in date 21 days before",
            "2027-01-31",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("gloves  163000"), 1)
        status, _h, text = self.c.request("GET", f"/ppe-item-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("gloves  163000"), 1)
        gloves = next(r for r in rows[1:] if r[1] == "gloves  163000")
        self.assertEqual(gloves[2:7], ["2", "1", "0", "1", "50.00%"])
        self.assertEqual(gloves[7:11], ["2", "2", "1", "1"])
        self.issue(
            "G-C163000",
            "W163000-C",
            "GLOVES 163000",
            "Size M163000",
            "2027-02-09",
            "Store 163000",
        )
        moved = self.board()
        self.assertIn("items: 2", moved)
        self.assertIn("live issues: 4", moved)
        self.assertIn("in date: 3", moved)
        self.assertIn("not-overdue share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
