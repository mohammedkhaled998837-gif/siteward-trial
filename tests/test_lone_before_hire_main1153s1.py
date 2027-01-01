"""Lone shift dated before the worker's hire date (main1153s1).

Hand calculation first (today 2027-01-11): Alpha1153 opened
2026-12-01; Mona1153 (EMP-1153) hired 2027-01-08. A lone shift
2027-01-07 08:00-12:00 every 60 minutes (slots 09:00/10:00/
11:00/12:00 = 4) is refused naming 2027-01-07 and hire
2027-01-08, shifts 0. The same shift on the hire day 2027-01-08
stands, shifts 1, live 1. Withdrawn (live 0), hire_date corrected
to 2027-01-09 stands, restore refused naming both dates, stays
withdrawn, live 0. Hire corrected back to 2027-01-08, restore
stands, live 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneBeforeHireMain1153s1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1153",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name, site_id, hire_date) "
            "VALUES('EMP-1153','Mona1153',1,'2027-01-08')"
        )
        conn.commit()
        conn.close()
        self.wid = self.sql("SELECT id FROM workers WHERE employee_id='EMP-1153'")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def schedule(self, work_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/lone-workers",
            {
                "worker_id": str(self.wid),
                "site_id": "1",
                "work_date": work_date,
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadia1153",
                "location": "North gate1153",
                "task": "Gate watch1153",
            },
        )
        return str(status), str(body)

    def edit_hire(self, hire_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/workers/EMP-1153",
            {
                "employee_id": "EMP-1153",
                "full_name": "Mona1153",
                "job_title": "Carpenter",
                "site_id": "1",
                "hire_date": hire_date,
                "employment_type": "employee",
                "company_id": "",
                "date_of_birth": "",
                "sex": "",
                "address": "",
                "day_to_day_supervised": "",
            },
        )
        return str(status), str(body)

    def test_lone_before_hire_refused_hire_day_stands(self) -> None:
        shifts = "SELECT COUNT(*) FROM lone_worker_shifts"
        live = "SELECT COUNT(*) FROM lone_worker_shifts WHERE withdrawn=0"

        # Day before hire: refused, nothing saved.
        status, body = self.schedule("2027-01-07")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("2027-01-07", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.sql(shifts), [(0,)])

        # Hire day itself stands.
        status, body = self.schedule("2027-01-08")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql(shifts), [(1,)])
        self.assertEqual(self.sql(live), [(1,)])
        shift_id = self.sql("SELECT id FROM lone_worker_shifts")[0][0]

        # Withdraw, correct hire past it, restore refused.
        status, _h, body = self.c.post(
            f"/lone-workers/{shift_id}/withdraw", {"reason": "Rota changed1153"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql(live), [(0,)])
        status, body = self.edit_hire("2027-01-09")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            f"/lone-workers/{shift_id}/restore", {"reason": "Rota back1153"}
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("2027-01-08", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql(live), [(0,)])

        # Control: hire back on the shift day, restore stands.
        status, body = self.edit_hire("2027-01-08")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            f"/lone-workers/{shift_id}/restore", {"reason": "Rota back1153"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql(live), [(1,)])


if __name__ == "__main__":
    unittest.main()
