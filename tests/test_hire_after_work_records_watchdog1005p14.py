"""Hire date cannot be moved after the worker's work records.

Hand calculation: today 2027-04-15; worker W1005P14 hired
2027-01-04. Standing PPE issued 2027-01-05, equipment assigned
2027-01-06, lone shift 2027-01-07, toolbox talk attended
2027-01-08: 4 records. A withdrawn PPE issue (2027-01-02) and an
absent toolbox row (2027-01-03) do not count. Editing hire_date
to 2027-01-09 must be refused naming 4 records, earliest the PPE
issue 2027-01-05, hire_date standing 2027-01-04. Editing it to
2027-01-05 (the PPE day itself) stands: 0 records before hire.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HireAfterWorkRecordsWatchdog1005P14Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1005P14",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        conn = sqlite3.connect(self.db)
        cur = conn.execute(
            "INSERT INTO workers(employee_id,full_name,job_title,site_id,"
            "hire_date,employment_type) VALUES(?,?,?,?,?,?)",
            ("W1005P14", "Mona1005P14", "Carpenter", 1, "2027-01-04", "employee"),
        )
        worker_pk = int(cur.lastrowid or 0)
        conn.execute(
            "INSERT INTO ppe_issues(issue_id,employee_id,item,issued_date,"
            "issued_by,replacement_interval_days) VALUES(?,?,?,?,?,?)",
            ("PPE1005P14", "W1005P14", "gloves", "2027-01-05", "Sam", 30),
        )
        conn.execute(
            "INSERT INTO ppe_issues(issue_id,employee_id,item,issued_date,"
            "issued_by,replacement_interval_days,withdrawn,withdraw_reason)"
            " VALUES(?,?,?,?,?,?,1,?)",
            ("PPE1005P14X", "W1005P14", "helmet", "2027-01-02", "Sam", 30, "dup"),
        )
        cur = conn.execute(
            "INSERT INTO equipment_items(item_id,kind,site,basis) VALUES(?,?,?,?)",
            ("EQ1005P14", "ladder", "Alpha1005P14", "1926.1053"),
        )
        conn.execute(
            "INSERT INTO equipment_assignments(item_id,employee_id,"
            "assigned_date) VALUES(?,?,?)",
            (int(cur.lastrowid or 0), "W1005P14", "2027-01-06"),
        )
        conn.execute(
            "INSERT INTO lone_worker_shifts(worker_id,site_id,work_date,"
            "start_time,end_time,interval_minutes,contact_name,location,"
            "created_date) VALUES(?,?,?,?,?,?,?,?,?)",
            (
                worker_pk,
                1,
                "2027-01-07",
                "08:00",
                "16:00",
                60,
                "Sam",
                "Bay 1",
                "2027-01-07",
            ),
        )
        for talk_date, present in (("2027-01-08", 1), ("2027-01-03", 0)):
            cur = conn.execute(
                "INSERT INTO toolbox_talks(site_id,talk_date,topic,presenter,"
                "created_date) VALUES(?,?,?,?,?)",
                (1, talk_date, f"Topic {talk_date}", "Sam", talk_date),
            )
            conn.execute(
                "INSERT INTO toolbox_attendance(talk_id,employee_id,"
                "full_name,present) VALUES(?,?,?,?)",
                (int(cur.lastrowid or 0), "W1005P14", "Mona1005P14", present),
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

    def edit_hire(self, hire_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/workers/W1005P14",
            {
                "employee_id": "W1005P14",
                "full_name": "Mona1005P14",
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

    def test_hire_moved_after_work_records_refused(self) -> None:
        # 4 standing work records, earliest PPE 2027-01-05.
        status, body = self.edit_hire("2027-01-09")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("hire_date 2027-01-09 is after 4 existing record(s)", body)
        self.assertIn("PPE issue 2027-01-05", body)
        self.assertEqual(
            self.sql("SELECT hire_date FROM workers WHERE employee_id='W1005P14'"),
            [("2027-01-04",)],
        )

        # Control: hire on the PPE day itself; 0 records before it.
        status, body = self.edit_hire("2027-01-05")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT hire_date FROM workers WHERE employee_id='W1005P14'"),
            [("2027-01-05",)],
        )


if __name__ == "__main__":
    unittest.main()
