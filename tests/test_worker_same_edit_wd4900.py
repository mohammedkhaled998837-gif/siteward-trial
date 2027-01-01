"""Worker edit with the recorded values refused.

Hand calculation: today 2027-01-11, worker W4900 Ana4900,
Carpenter, site 1, hired 2026-01-05, employee, no company;
audit "edited" lines 0. Submitting the edit form with every
recorded value must be refused naming W4900 and write no
audit line. A real name correction Ana4900 -> Anna4900
writes one audit line naming old -> new; resubmitting that
form is refused and audit lines stay 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WorkerSameEditWd4900Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Week Site4900",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,job_title,site_id,"
            "hire_date,employment_type) VALUES(?,?,?,?,?,?)",
            ("W4900", "Ana4900", "Carpenter", 1, "2026-01-05", "employee"),
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def edit(self, full_name: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/workers/W4900",
            {
                "employee_id": "W4900",
                "full_name": full_name,
                "job_title": "Carpenter",
                "site_id": "1",
                "hire_date": "2026-01-05",
                "employment_type": "employee",
                "company_id": "",
                "date_of_birth": "",
                "sex": "",
                "address": "",
                "day_to_day_supervised": "",
            },
        )
        return str(status), str(body)

    def edited_lines(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT detail FROM audit_log WHERE entity='worker' "
            "AND entity_id='W4900' AND event='edited'"
        )

    def test_recorded_values_refused_audit_stands(self) -> None:
        self.assertEqual(self.edited_lines(), [])

        # Every recorded value resubmitted: refused by name,
        # no false "no field changed" audit line.
        status, body = self.edit("Ana4900")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("W4900 already stands with these values", body)
        self.assertEqual(self.edited_lines(), [])
        self.assertEqual(
            self.sql("SELECT full_name FROM workers WHERE employee_id='W4900'"),
            [("Ana4900",)],
        )

        # Real name correction: one audit line, old -> new.
        status, body = self.edit("Anna4900")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        lines = self.edited_lines()
        self.assertEqual(len(lines), 1)
        self.assertIn("Ana4900 -> Anna4900", str(lines[0][0]))

        # Resubmitting the same form from another window is
        # refused; audit history stays one line.
        status, body = self.edit("Anna4900")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("W4900 already stands with these values", body)
        self.assertEqual(len(self.edited_lines()), 1)


if __name__ == "__main__":
    unittest.main()
