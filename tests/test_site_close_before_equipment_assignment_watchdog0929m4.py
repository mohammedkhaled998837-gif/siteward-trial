"""Closing a site before a standing equipment assignment is refused.

Hand calculation first (today pinned 2027-01-11):
- Site Alpha0929M4 opened 2026-12-01, worker W0929M4 on roster.
- Ladder L-0929M4 at Alpha0929M4, days basis 30, pass inspection
  2027-01-06: next due 2027-02-05, cleared through 2027-02-04.
- Assign to W0929M4 dated 2027-01-09 stands: assignments 1, open 1.
- Return dated 2027-01-10 stands: open 0, returned 1.
- Close dated 2027-01-08 refused naming equipment return
  2027-01-10; site stays open. Close dated 2027-01-09 refused the
  same way; site stays open.
- Close dated 2027-01-10 (the return day itself) stands:
  closed_date 2027-01-10, assignments still exactly 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
    "W0929M4,Worker0929M4,Fitter,Alpha0929M4,2026-12-02,2001-07-08,F,"
    "employee,yes\n"
)


class SiteCloseBeforeEquipmentAssignmentWatchdog0929M4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eq Co0929M4",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0929M4",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.post_ok(
            "/equipment",
            {
                "item_id": "L-0929M4",
                "kind": "ladder",
                "description": "ladder0929m4",
                "site": "Alpha0929M4",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.pk = self.sql("SELECT id FROM equipment_items WHERE item_id='L-0929M4'")[
            0
        ][0]
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2027-01-06",
                "inspector": "Dina0929M4",
                "result": "pass",
                "notes": "",
            },
        )
        self.post_ok(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W0929M4", "assigned_date": "2027-01-09"},
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_assignments WHERE returned_date=''"
            ),
            [(1,)],
        )
        self.post_ok(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-10", "note": "back0929m4"},
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_assignments WHERE returned_date=''"
            ),
            [(0,)],
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def test_close_before_assignment_and_return_refused(self) -> None:
        for closed_date in ("2027-01-08", "2027-01-09"):
            status, _h, body = self.c.post(
                "/sites/1/close",
                {
                    "closed_date": closed_date,
                    "closure_reason": "work finished0929m4",
                },
            )
            self.assertTrue(
                status.startswith("200"), (closed_date, status, body[-400:])
            )
            self.assertIn("equipment return", body)
            self.assertIn("2027-01-10", body)
            self.assertEqual(
                self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)]
            )

        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-10", "closure_reason": "work finished0929m4"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"), [("2027-01-10",)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(1,)])


if __name__ == "__main__":
    unittest.main()
