"""Hire date cannot be moved after a standing permit starts.

Hand calculation first (today 2027-01-11): site Alpha1043S5 opened
2026-12-01, company Own1043S5. W1043S5 hired 2027-01-04,
W1043S5B hired 2026-12-01. Permit HW1043S5 starts
2027-01-06T09:00 naming both: stands, permits 1, open 1.
Cancelled HW1043S5X starting 2027-01-05 naming W1043S5 is not
standing work. Editing W1043S5 hire_date to 2027-01-08 leaves
1 standing record before hire, earliest permit 2027-01-06, so it
is refused and hire_date stands 2027-01-04. Editing it to
2027-01-06, the permit start day itself, stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HireAfterPermitMain1043S5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name,opened_date) VALUES('Alpha1043S5','2026-12-01')"
        )
        conn.execute("INSERT INTO companies(name,kind) VALUES('Own1043S5','own')")
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,job_title,site_id,"
            "hire_date,employment_type) VALUES('W1043S5','Mona1043S5',"
            "'Carpenter',1,'2027-01-04','employee')"
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,hire_date,"
            "employment_type) VALUES('W1043S5B','Omar1043S5',1,"
            "'2026-12-01','employee')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def permit_fields(self, permit_id: str, starts: str, ends: str) -> dict[str, str]:
        return {
            "permit_id": permit_id,
            "type": "hot_work",
            "site": "Alpha1043S5",
            "location": "Bay1043S5",
            "company_id": "Own1043S5",
            "issued_by": "Sara1043S5",
            "starts_at": starts,
            "ends_at": ends,
            "workers": "W1043S5;W1043S5B",
            "controls": "firewatch1043s5",
        }

    def edit_hire(self, hire_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/workers/W1043S5",
            {
                "employee_id": "W1043S5",
                "full_name": "Mona1043S5",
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

    def test_hire_moved_after_permit_start_refused(self) -> None:
        status, _h, body = self.c.post(
            "/permits",
            self.permit_fields("HW1043S5", "2027-01-06T09:00", "2027-01-06T17:00"),
        )
        self.assertEqual(status, "303 See Other", body[-400:])
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(1,)]
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO permits(permit_id,type,site,location,company_id,"
            "issued_by,starts_at,ends_at,state,workers,controls) VALUES("
            "'HW1043S5X','hot_work','Alpha1043S5','Bay1043S5','Own1043S5',"
            "'Sara1043S5','2027-01-05T09:00','2027-01-05T17:00',"
            "'cancelled','W1043S5','firewatch1043s5')"
        )
        conn.commit()
        conn.close()

        # 1 standing record before 2027-01-08: permit 2027-01-06.
        status, body = self.edit_hire("2027-01-08")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("hire_date 2027-01-08 is after 1 existing record(s)", body)
        self.assertIn("permit 2027-01-06", body)
        self.assertEqual(
            self.sql("SELECT hire_date FROM workers WHERE employee_id='W1043S5'"),
            [("2027-01-04",)],
        )

        # Control: hire on the permit start day itself stands.
        status, body = self.edit_hire("2027-01-06")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT hire_date FROM workers WHERE employee_id='W1043S5'"),
            [("2027-01-06",)],
        )


if __name__ == "__main__":
    unittest.main()
