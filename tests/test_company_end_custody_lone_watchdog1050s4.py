"""Company ended before standing custody/lone work (watchdog1050s4).

Hand calculation first (today 2027-01-11): site Alpha1050S4 opened
2026-12-01; company Sub1050S4, worker W1050S4 Mona1050S4 hired
2026-12-01. Equipment EQ1050S4 ladder interval 30 days, pass
2027-01-04, due 2027-02-03, assigned to Mona1050S4 on 2027-01-09
(assignments 1, open 1). Lone shift 2027-01-10 08:00-12:00 every
60 minutes, slots 09:00/10:00/11:00/12:00 = 4, shifts 1. Ending
Sub1050S4 on 2027-01-08 is refused naming 1 equipment
assignment(s) latest 2027-01-09 and 1 lone shift(s) latest
2027-01-10; ended_date stays empty, counts unchanged. Control:
ending on 2027-01-10, the latest record date itself, stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyEndCustodyLoneWatchdog1050s4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S4",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/companies",
            {
                "name": "Sub1050S4",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel1050s4",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name, site_id, "
            "hire_date, company_id) VALUES('W1050S4','Mona1050S4',1,"
            "'2026-12-01',(SELECT id FROM companies "
            "WHERE name='Sub1050S4'))"
        )
        conn.commit()
        conn.close()
        self.cid = self.sql("SELECT id FROM companies WHERE name='Sub1050S4'")[0][0]
        self.wid = self.sql("SELECT id FROM workers WHERE employee_id='W1050S4'")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def test_end_before_custody_and_lone_refused_latest_date_stands(self) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": "EQ1050S4",
                "kind": "ladder",
                "description": "ladder1050s4",
                "site": "Alpha1050S4",
                "basis": "days",
                "interval_days": "30",
            },
        )
        item_pk = self.sql("SELECT id FROM equipment_items WHERE item_id='EQ1050S4'")[
            0
        ][0]
        self.post_ok(
            f"/equipment/{item_pk}/inspect",
            {
                "inspection_date": "2027-01-04",
                "inspector": "Dina1050S4",
                "result": "pass",
                "notes": "",
            },
        )
        self.post_ok(
            f"/equipment/{item_pk}/assign",
            {"employee_id": "W1050S4", "assigned_date": "2027-01-09"},
        )
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": str(self.wid),
                "site_id": "1",
                "work_date": "2027-01-10",
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadia1050S4",
                "location": "North gate1050s4",
                "task": "Gate watch1050s4",
            },
        )
        assignments = "SELECT COUNT(*) FROM equipment_assignments"
        open_assignments = (
            "SELECT COUNT(*) FROM equipment_assignments WHERE returned_date=''"
        )
        shifts = "SELECT COUNT(*) FROM lone_worker_shifts WHERE withdrawn=0"
        self.assertEqual(self.sql(assignments), [(1,)])
        self.assertEqual(self.sql(open_assignments), [(1,)])
        self.assertEqual(self.sql(shifts), [(1,)])
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-08", "reason": "done1050s4"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("1 equipment assignment(s) (latest 2027-01-09)", body)
        self.assertIn("1 lone shift(s) (latest 2027-01-10)", body)
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("",)],
        )
        self.assertEqual(self.sql(assignments), [(1,)])
        self.assertEqual(self.sql(open_assignments), [(1,)])
        self.assertEqual(self.sql(shifts), [(1,)])
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-10", "reason": "done1050s4"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("2027-01-10",)],
        )
        self.assertEqual(self.sql(assignments), [(1,)])
        self.assertEqual(self.sql(shifts), [(1,)])


if __name__ == "__main__":
    unittest.main()
