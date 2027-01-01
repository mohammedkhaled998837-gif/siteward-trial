"""Equipment assigned after its site closed is refused (real day).

Hand calculation first (today pinned 2027-01-11):
- Site Alpha0909K1 opened 2026-12-01, worker W0909K1 on roster.
- Ladder L-0909K1 at Alpha0909K1, days basis 30, pass inspection
  2027-01-06: next due 2027-02-05, cleared through 2027-02-04.
- Close Alpha0909K1 on 2027-01-08.
- Assign dated 2027-01-09 (one day after closure, still inside
  the cleared window): refused naming Alpha0909K1 and 2027-01-08;
  assignments stay exactly 0.
- Assign dated 2027-01-08 (the closure day itself): stands;
  assignments exactly 1, open exactly 1.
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
    "W0909K1,Worker0909K1,Fitter,Alpha0909K1,2026-12-02,2001-07-08,F,"
    "employee,yes\n"
)


class EquipmentAssignSiteLifeWatchdog0909K1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eq Co0909K1",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0909K1",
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
                "item_id": "L-0909K1",
                "kind": "ladder",
                "description": "ladder0909k1",
                "site": "Alpha0909K1",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.pk = self.sql("SELECT id FROM equipment_items WHERE item_id='L-0909K1'")[
            0
        ][0]
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2027-01-06",
                "inspector": "Dina0909K1",
                "result": "pass",
                "notes": "",
            },
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0909k1"},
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

    def test_assign_after_closure_refused_closure_day_stands(self) -> None:
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W0909K1", "assigned_date": "2027-01-09"},
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("Alpha0909K1", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(0,)])

        self.post_ok(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W0909K1", "assigned_date": "2027-01-08"},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(1,)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_assignments WHERE returned_date=''"
            ),
            [(1,)],
        )
