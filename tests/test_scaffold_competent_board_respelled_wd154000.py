"""Scaffold competent board counts a respelled person once.

Hand calculation first, as of 2027-02-10: "Mona 154000"
inspected SC-A154000 pass 2027-01-20 at site A; the same
person respelled "mona  154000" inspected SC-B154000 fail
2027-02-01 at site B; Omar154000 inspected SC-A154000 pass
2027-02-08. Expected: competent persons 2 not 3, live 3,
pass 2, fail 1, pass share 66.67%; Mona row live 2, pass 1,
fail 1, share 50.00%, scaffolds 2, sites 2, latest
SC-B154000 fail 2027-02-01, 9 days before; CSV header + 2
rows, live sum 3, "Mona 154000" once. Recording
"MONA 154000" inspecting SC-B154000 pass 2027-02-09 moves
the board: live 4, pass 3, share 75.00%, competent persons
still 2, Mona live 3 share 66.67%.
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


class ScaffoldCompetentBoardRespelledWd154000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A154000", "Site B154000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Scaffold Co154000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.scaffold("SC-A154000", 1)
        self.scaffold("SC-B154000", 2)
        self.inspect("SC-A154000", "2027-01-20", "Mona 154000", "pass")
        self.inspect("SC-B154000", "2027-02-01", "mona  154000", "fail")
        self.inspect("SC-A154000", "2027-02-08", "Omar154000", "pass")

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

    def pk(self, tag_id: str) -> int:
        return int(self.sql(f"SELECT id FROM scaffolds WHERE tag_id='{tag_id}'")[0][0])

    def scaffold(self, tag_id: str, site_id: int) -> None:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": str(site_id),
                "location": f"Elevation {tag_id}",
                "description": "Tube and coupler154000",
                "erected_date": "2027-01-04",
                "competent_person": "Lead154000",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )

    def inspect(self, tag_id: str, day: str, person: str, result: str) -> None:
        self.post_ok(
            f"/scaffolds/{self.pk(tag_id)}",
            {
                "form": "inspect",
                "inspected_date": day,
                "competent_person": person,
                "result": result,
                "findings": "Guardrail missing154000"
                if result == "fail"
                else "Complete154000",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request(
            "GET", f"/scaffold-competent-board?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_person_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "competent persons: 2",
            "live inspections: 3",
            "pass: 2",
            "fail: 1",
            "pass share: 66.67%",
            "2 live · 1 pass · 1 fail",
            "50.00%",
            "2 scaffolds · 2 sites",
            "SC-B154000 fail on 2027-02-01, 9 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 154000"), 1)
        status, _h, text = self.c.request(
            "GET", f"/scaffold-competent-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 154000"), 1)
        self.inspect("SC-B154000", "2027-02-09", "MONA 154000", "pass")
        moved = self.board()
        self.assertIn("competent persons: 2", moved)
        self.assertIn("live inspections: 4", moved)
        self.assertIn("pass: 3", moved)
        self.assertIn("pass share: 75.00%", moved)
        self.assertIn("3 live · 2 pass · 1 fail", moved)
        self.assertIn("66.67%", moved)


if __name__ == "__main__":
    unittest.main()
