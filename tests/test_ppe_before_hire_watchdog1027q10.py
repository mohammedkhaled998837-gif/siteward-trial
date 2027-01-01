"""PPE issued before the worker was hired is refused (real-day).

Hand calculation, today pinned 2027-01-11: Mona1027Q10 hired
2027-01-08, Omar1027Q10 hired 2027-01-10. A hard hat issued to
Mona on 2026-01-08 (year typed wrong) is a year before her hire
date and must be refused naming her and both dates, rows 0.
Issued on the hire date 2027-01-08 it stands, due 2027-01-08
plus 30 days = 2027-02-07, not overdue. Correcting that issue
to Omar (hired 2027-01-10, after the issue) is refused and the
issue stays Mona's. Gloves issued to Omar on 2027-01-10 stand,
due 2027-02-09; rows 2, live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeBeforeHireWatchdog1027Q10Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/sites",
            {
                "name": "Alpha1027Q10",
                "street_address": "1 Rd",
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
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,hire_date) "
            "VALUES('W1027Q10','Mona1027Q10','2027-01-08')"
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,hire_date) "
            "VALUES('W1027Q10B','Omar1027Q10','2027-01-10')"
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

    def issue(
        self, issue_id: str, worker: str, item: str, issued: str
    ) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": worker,
                "item": item,
                "specification": "M",
                "issued_date": issued,
                "issued_by": "Store1027Q10",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        return status, str(body)

    def test_issue_before_hire_refused_hire_date_stands(self) -> None:
        _status, body = self.issue("PPE1027Q10", "W1027Q10", "Hard hat", "2026-01-08")
        self.assertIn("Mona1027Q10", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("2026-01-08", body)
        self.assertEqual(self.sql("SELECT count(*) FROM ppe_issues"), [(0,)])

        status, _body = self.issue("PPE1027Q10", "W1027Q10", "Hard hat", "2027-01-08")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT count(*) FROM ppe_issues"), [(1,)])
        pk = self.sql("SELECT id FROM ppe_issues")[0][0]
        _s, _h, page = self.c.request("GET", "/ppe")
        self.assertIn("Live issues: 1", str(page))
        self.assertIn("overdue replacements: 0", str(page))
        self.assertIn("2027-02-07", str(page))

        _status, _h, body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "correct_worker",
                "employee_id": "W1027Q10B",
                "reason": "wrong worker",
                "actor": "Store1027Q10",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Omar1027Q10", str(body))
        self.assertIn("2027-01-10", str(body))
        self.assertEqual(
            self.sql("SELECT employee_id FROM ppe_issues"), [("W1027Q10",)]
        )

        status, _body = self.issue("PPE1027Q10B", "W1027Q10B", "Gloves", "2027-01-10")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT count(*) FROM ppe_issues"), [(2,)])
        _s, _h, page = self.c.request("GET", "/ppe")
        self.assertIn("Live issues: 2", str(page))
        self.assertIn("2027-02-09", str(page))


if __name__ == "__main__":
    unittest.main()
