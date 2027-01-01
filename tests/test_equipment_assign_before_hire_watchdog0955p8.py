"""Equipment assigned before the worker was hired.

Hand calculation first (today pinned 2027-01-11):
- Site Alpha0955P8 opened 2026-12-01. Mona0955P8 (W0955P8) hired
  2027-01-04; Omar0955P8 (W0955P8-B) hired 2026-12-01.
- Ladder EQ0955P8 pass 2026-12-10, interval 90 days -> next due
  2027-03-10, so it stands cleared on 2026-12-18, on 2027-01-04
  and today.
- Assign to Mona dated 2026-12-18: before her 2027-01-04 hire, so
  refused naming the dates; open assignments = 0.
- Assign to Omar dated 2026-12-18: after his hire, stands,
  open = 1; returned 2026-12-19, open = 0.
- Assign to Mona dated 2027-01-04, her hire day itself: stands,
  open = 1, assignee W0955P8.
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
    "W0955P8,Mona0955P8,Fitter,Alpha0955P8,2027-01-04,2001-07-08,F,"
    "employee,yes\n"
    "W0955P8-B,Omar0955P8,Fitter,Alpha0955P8,2026-12-01,2000-03-02,M,"
    "employee,yes\n"
)


class EquipmentAssignBeforeHire0955P8Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co0955P8",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Alpha0955P8",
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
                "item_id": "EQ0955P8",
                "kind": "ladder",
                "description": "ladder desc",
                "site": "Alpha0955P8",
                "basis": "days",
                "interval_days": "90",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM equipment_items WHERE item_id='EQ0955P8'")[0][0]
        )
        self.c.post(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2026-12-10",
                "inspector": "Dina0955P8",
                "result": "pass",
                "notes": "",
            },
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

    def assign(self, who: str, when: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": who, "assigned_date": when},
        )
        return status, body

    def test_assign_before_hire_refused_hire_day_stands(self) -> None:
        _status, body = self.assign("W0955P8", "2026-12-18")
        self.assertIn("2026-12-18", body)
        self.assertIn("2027-01-04", body)
        self.assertIn("hire", body.lower())
        self.assertEqual(self.open_assignments(), [])

        status, _body = self.assign("W0955P8-B", "2026-12-18")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.open_assignments(), [("W0955P8-B", "2026-12-18")])
        self.c.post(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2026-12-19", "note": "back"},
        )
        self.assertEqual(self.open_assignments(), [])

        status, _body = self.assign("W0955P8", "2027-01-04")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.open_assignments(), [("W0955P8", "2027-01-04")])


if __name__ == "__main__":
    unittest.main()
