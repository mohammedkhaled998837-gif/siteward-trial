"""PPE issue restored onto a hire date after its issue date.

Hand calculation first (today 2027-01-11, site Alpha1210S33
opened 2026-12-01): Mona1210S33 (W1210S33) hired 2027-01-05.
PPE-1210S33 hard hat issued 2027-01-07, interval 30 days as
entered, so replacement due 2027-02-06; live issues 1.
Withdrawn (entered twice, Dana1210S33, 2027-01-10); live 0.
Hire date corrected to 2027-01-09 stands because the withdrawn
issue blocks nothing. Restoring is then refused naming
Mona1210S33, issued 2027-01-07 and hire 2027-01-09; the issue
stays withdrawn and live stays 0. Control: hire corrected back
to 2027-01-07, the issue day itself, restore stands, live 1,
due still 2027-02-06.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeRestoreBeforeHireWatchdog1210s33Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1210S33",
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
            "VALUES('W1210S33','Mona1210S33',1,'2027-01-05')"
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

    def live(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM ppe_issues WHERE employee_id='W1210S33' "
            "AND withdrawn=0 AND replaced_by_id IS NULL AND returned_date=''"
        )

    def edit_hire(self, hire_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/workers/W1210S33",
            {
                "employee_id": "W1210S33",
                "full_name": "Mona1210S33",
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

    def test_restore_before_corrected_hire_refused_issue_day_stands(self) -> None:
        status, _h, body = self.c.post(
            "/ppe",
            {
                "issue_id": "PPE-1210S33",
                "employee_id": "W1210S33",
                "item": "Hard hat",
                "specification": "Type I1210S33",
                "issued_date": "2027-01-07",
                "issued_by": "Store1210S33",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), [(1,)])
        pk = self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-1210S33'")[0][0]

        status, _h, body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice1210S33",
                "actor": "Dana1210S33",
                "event_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), [(0,)])

        status, body = self.edit_hire("2027-01-09")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        status, _h, body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed1210S33",
                "actor": "Dana1210S33",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Mona1210S33", str(body))
        self.assertIn("2027-01-07", str(body))
        self.assertIn("2027-01-09", str(body))
        self.assertEqual(self.live(), [(0,)])

        status, body = self.edit_hire("2027-01-07")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed1210S33",
                "actor": "Dana1210S33",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), [(1,)])
        _s, _h, page = self.c.request("GET", "/ppe")
        self.assertIn("2027-02-06", str(page))


if __name__ == "__main__":
    unittest.main()
