"""Equipment returned after its site closed is refused (real day).

Hand calculation first (today pinned 2027-01-11):
- Site Alpha1050S30 opened 2026-12-01, worker W1050S30 on roster.
- Ladder L-1050S30 at Alpha1050S30, days basis 30, pass inspection
  2027-01-06: next due 2027-02-05.
- Assign to W1050S30 dated 2027-01-07: assignments 1, open 1.
- Close Alpha1050S30 on 2027-01-08: stands (assigned inside site
  life, no return recorded yet).
- Return dated 2027-01-09: refused naming Alpha1050S30 and
  2027-01-08; open stays 1, returned_date stays empty.
- Return dated 2027-01-08 (the closure day itself): stands;
  open 0, returned_date 2027-01-08.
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
    "W1050S30,Worker1050S30,Fitter,Alpha1050S30,2026-12-02,2001-07-08,F,"
    "employee,yes\n"
)


class EquipmentReturnSiteLifeWatchdog1050S30Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eq Co1050S30",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S30",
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
                "item_id": "L-1050S30",
                "kind": "ladder",
                "description": "ladder1050s30",
                "site": "Alpha1050S30",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.pk = self.sql("SELECT id FROM equipment_items WHERE item_id='L-1050S30'")[
            0
        ][0]
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2027-01-06",
                "inspector": "Dina1050S30",
                "result": "pass",
                "notes": "",
            },
        )
        self.post_ok(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W1050S30", "assigned_date": "2027-01-07"},
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050s30"},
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

    def test_return_after_closure_refused_closure_day_stands(self) -> None:
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-09", "note": ""},
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("Alpha1050S30", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT returned_date FROM equipment_assignments"), [("",)]
        )

        self.post_ok(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-08", "note": ""},
        )
        self.assertEqual(
            self.sql("SELECT returned_date FROM equipment_assignments"),
            [("2027-01-08",)],
        )
