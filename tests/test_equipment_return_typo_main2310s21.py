"""Mistyped equipment return date/note correctable on screen.

Hand calculation first (today pinned 2027-01-11):
- Site Alpha2310S21 opened 2026-12-01. Mona2310S21 (W2310S21) and
  Omar2310S21 (O2310S21) hired 2026-12-01.
- Ladder LD-2310S21, days basis 90, pass 2026-12-10 -> next due
  2027-03-10, cleared through today.
- Omar assigned 2027-01-06; return typed 2027-01-10 note "rung bent"
  (really 2027-01-08, note "all sound"). Total 1, open 0.
- Assign Mona 2027-01-09 refused: custody stands until 2027-01-10.
- Identical / blank date / blank note / no-reason / future
  2027-01-12 / 2027-01-05 before assigned corrections refused,
  return stays 2027-01-10 "rung bent", total 1.
- Correct to 2027-01-08 "all sound" stands: total still 1, both
  screens show the form, audit old -> new. Assign Mona 2027-01-09
  then stands: open 1, total 2.
- Correcting Omar's return back to 2027-01-10 refused naming Mona's
  custody from 2027-01-09; return stays 2027-01-08.
- Note-only correction (date absent) to "checked sound" stands,
  date kept 2027-01-08.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
    "W2310S21,Mona2310S21,Fitter,Alpha2310S21,2026-12-01,2001-07-08,F,"
    "employee,yes\n"
    "O2310S21,Omar2310S21,Fitter,Alpha2310S21,2026-12-01,2000-03-02,M,"
    "employee,yes\n"
)


class EquipmentReturnTypoMain2310S21Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co2310S21",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Alpha2310S21",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        self.c.post(
            "/equipment",
            {
                "item_id": "LD-2310S21",
                "kind": "ladder",
                "description": "ladder desc",
                "site": "Alpha2310S21",
                "basis": "days",
                "interval_days": "90",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM equipment_items WHERE item_id='LD-2310S21'")[0][0]
        )
        self.c.post(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2026-12-10",
                "inspector": "Dina2310S21",
                "result": "pass",
                "notes": "",
            },
        )
        self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "O2310S21", "assigned_date": "2027-01-06"},
        )
        self.c.post(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-10", "note": "rung bent"},
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def assignments(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT employee_id, assigned_date, returned_date, return_note "
            "FROM equipment_assignments ORDER BY id"
        )

    def correct(self, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(f"/equipment/{self.pk}/correct-return", fields)
        return status, body

    def test_mistyped_return_correctable_under_return_rules(self) -> None:
        self.assertEqual(
            self.assignments(), [("O2310S21", "2027-01-06", "2027-01-10", "rung bent")]
        )

        status, body = self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W2310S21", "assigned_date": "2027-01-09"},
        )[:3:2]
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("2027-01-10", body)
        self.assertEqual(len(self.assignments()), 1)

        refused = [
            {"returned_date": "2027-01-10", "note": "rung bent", "reason": "same"},
            {"returned_date": "", "note": "all sound", "reason": "blank date"},
            {"returned_date": "2027-01-08", "note": "", "reason": "blank note"},
            {"returned_date": "2027-01-08", "note": "all sound", "reason": ""},
            {"returned_date": "2027-01-12", "note": "all sound", "reason": "future"},
            {
                "returned_date": "2027-01-05",
                "note": "all sound",
                "reason": "before assigned",
            },
        ]
        for fields in refused:
            status, _body = self.correct(fields)
            self.assertTrue(status.startswith("400"), (fields, status))
            self.assertEqual(
                self.assignments(),
                [("O2310S21", "2027-01-06", "2027-01-10", "rung bent")],
            )

        status, _body = self.correct(
            {
                "returned_date": "2027-01-08",
                "note": "all sound",
                "reason": "return typed two days late",
            }
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.assignments(), [("O2310S21", "2027-01-06", "2027-01-08", "all sound")]
        )
        for path in ("/equipment", "/ladders"):
            _s, _h, page = self.c.request("GET", path)
            self.assertIn("correct-return", page)
        audit = self.sql(
            "SELECT detail FROM audit_log WHERE entity='equipment' "
            "AND event LIKE '%return%correct%'"
        )
        self.assertEqual(len(audit), 1)
        self.assertIn("2027-01-10 -> 2027-01-08", str(audit[0][0]))
        self.assertIn("rung bent -> all sound", str(audit[0][0]))
        self.assertIn("return typed two days late", str(audit[0][0]))

        status, _h, _b = self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W2310S21", "assigned_date": "2027-01-09"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(len(self.assignments()), 2)

        status, body = self.correct(
            {
                "returned_date": "2027-01-10",
                "note": "all sound",
                "reason": "into Mona custody",
            }
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("W2310S21", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.assignments()[0][2], "2027-01-08")

        status, _body = self.correct(
            {"note": "checked sound", "reason": "note wording"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.assignments()[0],
            ("O2310S21", "2027-01-06", "2027-01-08", "checked sound"),
        )


if __name__ == "__main__":
    unittest.main()
