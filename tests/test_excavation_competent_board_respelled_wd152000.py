"""Excavation competent board counts a respelled person once.

Hand calculation first, as of 2027-02-10: "Mona 152000"
inspected EX-A152000 safe 2027-01-20 at site A; the same
person respelled "mona  152000" inspected EX-B152000 hazard
2027-02-01 at site B; Omar152000 inspected EX-A152000 safe
2027-02-08. Expected: competent people 2 not 3, live 3,
safe 2, hazard 1, safe share 66.67%; Mona row live 2, safe 1,
hazard 1, share 50.00%, excavations 2, sites 2, latest
EX-B152000 hazard_found 2027-02-01, 9 days before; CSV
header + 2 rows, live sum 3, "Mona 152000" once. Recording
"MONA 152000" inspecting EX-B152000 safe 2027-02-09 moves
the board: live 4, safe 3, share 75.00%, competent people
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


class ExcavationCompetentBoardRespelledWd152000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A152000", "Site B152000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Competent Co152000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.excavation("EX-A152000", 1)
        self.excavation("EX-B152000", 2)
        self.record("EX-A152000", "2027-01-20", "Mona 152000", "safe_to_enter")
        self.record("EX-B152000", "2027-02-01", "mona  152000", "hazard_found")
        self.record("EX-A152000", "2027-02-08", "Omar152000", "safe_to_enter")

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

    def pk(self, excavation_id: str) -> int:
        return int(
            self.sql(
                f"SELECT id FROM excavations WHERE excavation_id='{excavation_id}'"
            )[0][0]
        )

    def excavation(self, excavation_id: str, site_id: int) -> None:
        self.post_ok(
            "/excavations",
            {
                "excavation_id": excavation_id,
                "site_id": str(site_id),
                "location": f"Trench {excavation_id}",
                "depth_feet": "6",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-04",
                "notes": "",
            },
        )

    def record(self, excavation_id: str, day: str, person: str, result: str) -> None:
        self.post_ok(
            f"/excavations/{self.pk(excavation_id)}",
            {
                "form": "inspect",
                "inspected_date": day,
                "competent_person": person,
                "result": result,
                "findings": "cave-in evidence152000"
                if result == "hazard_found"
                else "",
                "precautions": "",
                "notes": "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request(
            "GET", f"/excavation-competent-board?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_person_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "competent people: 2",
            "live inspections: 3",
            "safe to enter: 2",
            "hazard found: 1",
            "safe share: 66.67%",
            "2 live · 1 safe to enter · 1 hazard found",
            "50.00%",
            "2 excavations · 2 sites",
            "EX-B152000 hazard_found on 2027-02-01, 9 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 152000"), 1)
        status, _h, text = self.c.request(
            "GET", f"/excavation-competent-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 152000"), 1)
        self.record("EX-B152000", "2027-02-09", "MONA 152000", "safe_to_enter")
        moved = self.board()
        self.assertIn("competent people: 2", moved)
        self.assertIn("live inspections: 4", moved)
        self.assertIn("safe to enter: 3", moved)
        self.assertIn("safe share: 75.00%", moved)
        self.assertIn("3 live · 2 safe to enter · 1 hazard found", moved)
        self.assertIn("66.67%", moved)


if __name__ == "__main__":
    unittest.main()
