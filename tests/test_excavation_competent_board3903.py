"""Excavation competent board: inspections per competent person.

Hand calculation first (README, Excavations: 29 CFR
1926.651(k)(1) daily competent-person inspection, (k)(2)
removal on hazard; no quota or safe-rate target assumed),
as of 2027-02-10:
- =Mona3903 <b>lead</b>: EX-A3903 safe 2027-01-20, EX-B3903
  hazard 2027-02-01, EX-C3903 safe 2027-02-05 withdrawn,
  EX-A3903 safe 2027-02-15 after. Live 2, safe 1, hazard 1,
  share 50.00%, excavations 2, sites 2, latest EX-B3903
  hazard_found 2027-02-01, 9 days before.
- Omar3903: EX-C3903 safe 2027-02-03 (excavation later
  withdrawn), EX-A3903 safe 2027-02-08. Live 1, safe 1,
  share 100.00%, latest EX-A3903, 2 days before.
- Sara3903: EX-B3903 safe 2027-02-20 only, after. Live 0,
  share undefined, no live inspection by then.
Totals: competent people 3, live inspections 3, safe 2,
hazard 1, safe share 66.67%, withdrawn 1, on withdrawn
excavations 1, after as-of 2. CSV header + 3 rows, asof in
every row, formula name escaped. Recording Sara3903
inspecting EX-A3903 safe on 2027-02-09 moves the board:
live 4, safe 3, share 75.00%.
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
MONA = "=Mona3903 <b>lead</b>"


class ExcavationCompetentBoard3903Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3903", "Site B3903"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Competent Co3903",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.excavation("EX-A3903", 1)
        self.excavation("EX-B3903", 2)
        self.excavation("EX-C3903", 1)
        self.record("EX-A3903", "2027-01-20", MONA, "safe_to_enter")
        self.record("EX-B3903", "2027-02-01", MONA, "hazard_found")
        gone = self.record("EX-C3903", "2027-02-05", MONA, "safe_to_enter")
        self.post_ok(
            f"/excavations/{self.pk('EX-C3903')}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(gone),
                "reason": "wrong trench3903",
                "actor": "Lead3903",
                "event_date": "2027-02-05",
            },
        )
        self.record("EX-A3903", "2027-02-15", MONA, "safe_to_enter")
        self.record("EX-C3903", "2027-02-03", "Omar3903", "safe_to_enter")
        self.record("EX-A3903", "2027-02-08", "Omar3903", "safe_to_enter")
        self.record("EX-B3903", "2027-02-20", "Sara3903", "safe_to_enter")
        self.post_ok(
            f"/excavations/{self.pk('EX-C3903')}",
            {
                "form": "withdraw",
                "reason": "trench backfilled3903",
                "actor": "Lead3903",
                "event_date": "2027-02-09",
            },
        )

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

    def record(self, excavation_id: str, day: str, person: str, result: str) -> int:
        self.post_ok(
            f"/excavations/{self.pk(excavation_id)}",
            {
                "form": "inspect",
                "inspected_date": day,
                "competent_person": person,
                "result": result,
                "findings": "cave-in evidence3903" if result == "hazard_found" else "",
                "precautions": "",
                "notes": "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM excavation_inspections")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/excavation-competent-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Excavation competent board",
            "competent people: 3",
            "live inspections: 3",
            "safe to enter: 2",
            "hazard found: 1",
            "withdrawn: 1",
            "on withdrawn excavations: 1",
            "after as-of: 2",
            "safe share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "EX-B3903",
            "9 days",
            "no live inspection by then",
            "/excavation-competent-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/excavation-competent-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3903", text)
        self.record("EX-A3903", "2027-02-09", "Sara3903", "safe_to_enter")
        moved = self.board()
        self.assertIn("live inspections: 4", moved)
        self.assertIn("safe to enter: 3", moved)
        self.assertIn("safe share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("safe share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live inspections:", bad)
        _status, _h, text = self.c.request("GET", "/excavation-competent-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
