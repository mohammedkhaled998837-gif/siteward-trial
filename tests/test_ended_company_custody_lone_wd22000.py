"""Ended-company worker: custody and lone work after the end refused.

Hand calculation first (today 2027-01-11): Steel22000 ended
2027-01-08. Sara22000 (W22000) was hired 2027-01-04 for
Steel22000; Omar22001 (W22001) has no ended company.

- Ladder H-22000 (30 days, pass 2027-01-04, due 2027-02-03):
  assigning to Sara on 2027-01-09 is refused naming Sara,
  Steel22000 and 2027-01-08, assignments 0. Assigning on the
  ended date 2027-01-08 stands (open 1), returning 2027-01-09
  stands (open 0, total 1), assigning to Omar 2027-01-09 stands
  (open 1, total 2).
- PPE-22000 hard hat to Sara issued 2027-01-09 is refused, live
  0; issued 2027-01-08 stands, due 2027-02-07, live 1. A
  replacement issued 2027-01-09 is refused, live and total stay
  1. Gloves to Omar issued 2027-01-09 stand (live 2); correcting
  the gloves to Sara is refused, they stay Omar's.
- A lone shift for Sara on 2027-01-09 08:00-12:00 every 60
  minutes is refused, shifts 0. On 2027-01-08 it stands with
  check-ins due 09:00, 10:00, 11:00, 12:00 (4 slots). Omar's
  2027-01-09 shift stands; shifts 2.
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
    "employment_type,day_to_day_supervised,company\n"
    "W22000,Sara22000,Welder,Alpha22000,2027-01-04,2001-07-08,F,"
    "subcontractor,yes,Steel22000\n"
    "W22001,Omar22001,Fitter,Alpha22000,2027-01-04,2000-03-02,M,"
    "employee,yes,Main22000\n"
)


class EndedCompanyCustodyLoneWd22000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Main22000 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha22000",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.site_id = self.sql("SELECT id FROM sites WHERE name='Alpha22000'")[0][0]
        self.post_ok(
            "/companies",
            {
                "name": "Steel22000",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel22000",
            },
        )
        self.company_id = self.sql("SELECT id FROM companies WHERE name='Steel22000'")[
            0
        ][0]
        self.post_ok(
            "/companies",
            {
                "name": "Main22000",
                "kind": "own",
                "contact": "",
                "scope": "own22000",
            },
        )
        self.post_ok(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster22000.csv", ROSTER.encode())},
        )
        self.assertEqual(
            self.sql("SELECT company_id FROM workers WHERE employee_id='W22000'"),
            [(self.company_id,)],
        )
        self.sara_id = self.sql("SELECT id FROM workers WHERE employee_id='W22000'")[0][
            0
        ]
        self.omar_id = self.sql("SELECT id FROM workers WHERE employee_id='W22001'")[0][
            0
        ]
        self.post_ok(
            f"/companies/{self.company_id}/end",
            {"ended_date": "2027-01-08", "reason": "scope complete22000"},
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str], files: Any = None) -> str:
        status, _h, body = self.c.post(path, fields, files=files)
        self.assertTrue(
            status.startswith(("200", "303", "400")), (path, status, body[-400:])
        )
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def assert_refused_after_end(self, body: str) -> None:
        self.assertIn("Sara22000", body)
        self.assertIn("Steel22000", body)
        self.assertIn("2027-01-08", body)

    def test_custody_and_lone_work_after_company_ended(self) -> None:
        # Equipment assignment.
        self.post_ok(
            "/equipment",
            {
                "item_id": "H-22000",
                "kind": "ladder",
                "description": "ladder22000",
                "site": "Alpha22000",
                "basis": "days",
                "interval_days": "30",
            },
        )
        item_pk = self.sql("SELECT id FROM equipment_items WHERE item_id='H-22000'")[0][
            0
        ]
        self.post_ok(
            f"/equipment/{item_pk}/inspect",
            {
                "inspection_date": "2027-01-04",
                "inspector": "Dina22000",
                "result": "pass",
                "notes": "",
            },
        )
        body = self.post_ok(
            f"/equipment/{item_pk}/assign",
            {"employee_id": "W22000", "assigned_date": "2027-01-09"},
        )
        self.assert_refused_after_end(body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(0,)])
        self.post_ok(
            f"/equipment/{item_pk}/assign",
            {"employee_id": "W22000", "assigned_date": "2027-01-08"},
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_assignments WHERE returned_date=''"
            ),
            [(1,)],
        )
        self.post_ok(
            f"/equipment/{item_pk}/return",
            {"returned_date": "2027-01-09", "note": "back22000"},
        )
        self.post_ok(
            f"/equipment/{item_pk}/assign",
            {"employee_id": "W22001", "assigned_date": "2027-01-09"},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(2,)])
        self.assertIn("assigned to W22001", self.get_ok("/equipment"))

        # PPE issue, replacement and worker correction.
        body = self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-22000",
                "employee_id": "W22000",
                "item": "hard hat",
                "specification": "white22000",
                "issued_date": "2027-01-09",
                "issued_by": "Dina22000",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        self.assert_refused_after_end(body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM ppe_issues"), [(0,)])
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-22000",
                "employee_id": "W22000",
                "item": "hard hat",
                "specification": "white22000",
                "issued_date": "2027-01-08",
                "issued_by": "Dina22000",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        hat_pk = self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-22000'")[0][0]
        self.assertIn("Live issues: 1", self.get_ok("/ppe"))
        self.assertIn("2027-02-07", self.get_ok(f"/ppe/{hat_pk}"))
        body = self.post_ok(
            f"/ppe/{hat_pk}",
            {
                "form": "replace",
                "new_issue_id": "PPE-22002",
                "specification": "white22000",
                "issued_date": "2027-01-09",
                "issued_by": "Dina22000",
                "replacement_interval_days": "30",
                "reason": "cracked22000",
            },
        )
        self.assert_refused_after_end(body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM ppe_issues"), [(1,)])
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-22001",
                "employee_id": "W22001",
                "item": "gloves",
                "specification": "large22000",
                "issued_date": "2027-01-09",
                "issued_by": "Dina22000",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        gloves_pk = self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-22001'")[0][
            0
        ]
        self.assertIn("Live issues: 2", self.get_ok("/ppe"))
        body = self.post_ok(
            f"/ppe/{gloves_pk}",
            {
                "form": "correct_worker",
                "employee_id": "W22000",
                "reason": "handed to Sara22000",
                "actor": "Dina22000",
                "event_date": "2027-01-10",
            },
        )
        self.assert_refused_after_end(body)
        self.assertEqual(
            self.sql("SELECT employee_id FROM ppe_issues WHERE issue_id='PPE-22001'"),
            [("W22001",)],
        )

        # Lone shift scheduling.
        def schedule(worker_id: int, work_date: str) -> str:
            return self.post_ok(
                "/lone-workers",
                {
                    "worker_id": str(worker_id),
                    "site_id": str(self.site_id),
                    "work_date": work_date,
                    "start_time": "08:00",
                    "end_time": "12:00",
                    "interval_minutes": "60",
                    "contact_name": "Nadia22000",
                    "location": "North gate22000",
                    "task": "Gate watch22000",
                },
            )

        body = schedule(self.sara_id, "2027-01-09")
        self.assert_refused_after_end(body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_shifts"), [(0,)])
        schedule(self.sara_id, "2027-01-08")
        shift_pk = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        detail = self.get_ok(f"/lone-workers/{shift_pk}?as_of=2027-01-08T12:00")
        self.assertIn("Met 0, missed 4, not yet due 0", detail)
        schedule(self.omar_id, "2027-01-09")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_shifts"), [(2,)])


if __name__ == "__main__":
    unittest.main()
