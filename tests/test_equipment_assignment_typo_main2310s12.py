"""Mistyped equipment assignment holder/date correctable on screen.

Hand calculation first (today pinned 2027-01-11):
- Site Alpha2310S12 opened 2026-12-01. Mona2310S12 (W2310S12) hired
  2026-12-01; Omar2310S12 (O2310S12) hired 2027-01-05.
- Ladder LD-2310S12, days basis 90, pass 2026-12-10 -> next due
  2027-03-10, cleared through today.
- Prior custody: Omar assigned 2027-01-06, returned 2027-01-07.
  Current custody typed Mona from 2027-01-08 (really Omar).
  Open assignments 1, total 2.
- Identical / blank / no-reason / unknown-worker / future
  corrections refused, open stays Mona 2027-01-08, total 2.
- Omar dated 2027-01-04 refused (before his 2027-01-05 hire);
  date 2026-12-09 refused (before the pass, never inspected then).
- Mona 2027-01-08 -> Omar 2027-01-08 stands: open 1 Omar, total
  still 2, both screens name O2310S12, audit old -> new.
- Date-only correction (holder absent) to 2027-01-09 stands, Omar
  kept. Return 2027-01-10 stands; correcting after return refused.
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
    "W2310S12,Mona2310S12,Fitter,Alpha2310S12,2026-12-01,2001-07-08,F,"
    "employee,yes\n"
    "O2310S12,Omar2310S12,Fitter,Alpha2310S12,2027-01-05,2000-03-02,M,"
    "employee,yes\n"
)


class EquipmentAssignmentTypoMain2310S12Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co2310S12",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Alpha2310S12",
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
                "item_id": "LD-2310S12",
                "kind": "ladder",
                "description": "ladder desc",
                "site": "Alpha2310S12",
                "basis": "days",
                "interval_days": "90",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM equipment_items WHERE item_id='LD-2310S12'")[0][0]
        )
        self.c.post(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2026-12-10",
                "inspector": "Dina2310S12",
                "result": "pass",
                "notes": "",
            },
        )
        self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "O2310S12", "assigned_date": "2027-01-06"},
        )
        self.c.post(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-07", "note": "back"},
        )
        self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W2310S12", "assigned_date": "2027-01-08"},
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def open_assignments(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT employee_id, assigned_date FROM equipment_assignments "
            "WHERE returned_date='' ORDER BY id"
        )

    def total(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM equipment_assignments")[0][0])

    def correct(self, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/correct-assignment", fields
        )
        return status, body

    def test_mistyped_holder_correctable_under_assignment_rules(self) -> None:
        self.assertEqual(self.open_assignments(), [("W2310S12", "2027-01-08")])
        self.assertEqual(self.total(), 2)

        refused = [
            {
                "employee_id": "W2310S12",
                "assigned_date": "2027-01-08",
                "reason": "same",
            },
            {
                "employee_id": "",
                "assigned_date": "2027-01-08",
                "reason": "blank holder",
            },
            {"employee_id": "O2310S12", "assigned_date": "", "reason": "blank date"},
            {"employee_id": "O2310S12", "assigned_date": "2027-01-08", "reason": ""},
            {
                "employee_id": "X2310S12",
                "assigned_date": "2027-01-08",
                "reason": "unknown",
            },
            {
                "employee_id": "O2310S12",
                "assigned_date": "2027-01-12",
                "reason": "future",
            },
        ]
        for fields in refused:
            status, _body = self.correct(fields)
            self.assertTrue(status.startswith("400"), (fields, status))
            self.assertEqual(self.open_assignments(), [("W2310S12", "2027-01-08")])
            self.assertEqual(self.total(), 2)

        status, body = self.correct(
            {
                "employee_id": "O2310S12",
                "assigned_date": "2027-01-04",
                "reason": "before hire",
            }
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("2027-01-05", body)
        self.assertEqual(self.open_assignments(), [("W2310S12", "2027-01-08")])

        status, body = self.correct(
            {
                "employee_id": "W2310S12",
                "assigned_date": "2026-12-09",
                "reason": "before pass",
            }
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("never inspected", body)
        self.assertEqual(self.open_assignments(), [("W2310S12", "2027-01-08")])

        status, _body = self.correct(
            {
                "employee_id": "O2310S12",
                "assigned_date": "2027-01-08",
                "reason": "wrong holder typed",
            }
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.open_assignments(), [("O2310S12", "2027-01-08")])
        self.assertEqual(self.total(), 2)
        for path in ("/equipment", "/ladders"):
            _s, _h, page = self.c.request("GET", path)
            self.assertIn("assigned to O2310S12", page)
            self.assertIn("correct-assignment", page)
        audit = self.sql(
            "SELECT detail FROM audit_log WHERE entity='equipment' "
            "AND event LIKE '%assignment%correct%'"
        )
        self.assertEqual(len(audit), 1)
        self.assertIn("W2310S12 -> O2310S12", str(audit[0][0]))
        self.assertIn("wrong holder typed", str(audit[0][0]))

        status, _body = self.correct(
            {"assigned_date": "2027-01-09", "reason": "date typed a day early"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.open_assignments(), [("O2310S12", "2027-01-09")])

        self.c.post(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-10", "note": "back"},
        )
        self.assertEqual(self.open_assignments(), [])
        status, body = self.correct(
            {
                "employee_id": "W2310S12",
                "assigned_date": "2027-01-09",
                "reason": "too late",
            }
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("no open assignment", body)
        self.assertEqual(self.total(), 2)


if __name__ == "__main__":
    unittest.main()
