"""Backdated equipment assignment overlapping standing custody.

Hand calculation first (today pinned 2027-01-11):
- Site Alpha1016Q1 opened 2026-12-01. Mona1016Q1 (W1016Q1) and
  Omar1016Q1 (W1016Q1-B), both hired 2026-12-01.
- Ladder EQ1016Q1 pass 2026-12-10, interval 90 days -> next due
  2027-03-10, cleared on every date below and today.
- Assign to Mona 2027-01-04, return 2027-01-08: custody interval
  [2027-01-04, 2027-01-08), total assignments 1, open 0.
- Backdated assign to Omar 2027-01-06, inside Mona's custody:
  refused naming EQ1016Q1, W1016Q1 and both custody dates;
  total stays 1, open 0 (not two holders on 2027-01-06/07).
- Backdated assign to Omar 2027-01-02, before Mona's custody: the
  new assignment is open-ended, so it would overlap
  2027-01-04..08; refused naming the same custody, total 1, open 0.
- Assign to Omar 2027-01-08, the return day itself (touching
  interval): stands, total 2, open 1, holder W1016Q1-B.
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
    "W1016Q1,Mona1016Q1,Fitter,Alpha1016Q1,2026-12-01,2001-07-08,F,"
    "employee,yes\n"
    "W1016Q1-B,Omar1016Q1,Fitter,Alpha1016Q1,2026-12-01,2000-03-02,M,"
    "employee,yes\n"
)


class EquipmentAssignOverlap1016Q1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co1016Q1",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Alpha1016Q1",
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
                "item_id": "EQ1016Q1",
                "kind": "ladder",
                "description": "ladder desc",
                "site": "Alpha1016Q1",
                "basis": "days",
                "interval_days": "90",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM equipment_items WHERE item_id='EQ1016Q1'")[0][0]
        )
        self.c.post(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2026-12-10",
                "inspector": "Dina1016Q1",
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

    def assignments(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT employee_id, assigned_date, returned_date "
            "FROM equipment_assignments ORDER BY id"
        )

    def assign(self, who: str, when: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": who, "assigned_date": when},
        )
        return status, body

    def test_backdated_assign_overlapping_custody_refused(self) -> None:
        status, _body = self.assign("W1016Q1", "2027-01-04")
        self.assertTrue(status.startswith("303"), status)
        self.c.post(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-08", "note": "back"},
        )
        self.assertEqual(self.assignments(), [("W1016Q1", "2027-01-04", "2027-01-08")])

        for when in ("2027-01-06", "2027-01-02"):
            _status, body = self.assign("W1016Q1-B", when)
            self.assertIn("EQ1016Q1", body)
            self.assertIn("W1016Q1", body)
            self.assertIn("2027-01-04", body)
            self.assertIn("2027-01-08", body)
            self.assertEqual(
                self.assignments(), [("W1016Q1", "2027-01-04", "2027-01-08")]
            )

        status, _body = self.assign("W1016Q1-B", "2027-01-08")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.assignments(),
            [
                ("W1016Q1", "2027-01-04", "2027-01-08"),
                ("W1016Q1-B", "2027-01-08", ""),
            ],
        )


if __name__ == "__main__":
    unittest.main()
