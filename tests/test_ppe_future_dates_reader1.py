"""PPE happened dates typed tomorrow are refused (real-day).

Hand expectation, today 2027-01-11: issuing, replacing or
returning PPE is something that happened, so a date typed one
day late (2027-01-12, the usual typo when an employee leaves
mid-period and hands PPE back) is refused naming the date and
today, and nothing is stored. The same actions dated today
record normally.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeFutureDatesReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/sites",
            {
                "name": "S",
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
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES('W1','Ana',1)"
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

    def issue(self, issue_id: str, item: str, issued: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": "W1",
                "item": item,
                "specification": "M",
                "issued_date": issued,
                "issued_by": "Store",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        return status, str(body)

    def test_tomorrow_issue_replace_return_refused(self) -> None:
        status, body = self.issue("PPE-1", "Hard hat", "2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT count(*) FROM ppe_issues"), [(0,)])

        status, _body = self.issue("PPE-1", "Hard hat", "2027-01-11")
        self.assertTrue(status.startswith("303"), status)
        pk = self.sql("SELECT id FROM ppe_issues")[0][0]

        status, _h, body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "return",
                "returned_date": "2027-01-12",
                "reason": "left",
                "actor": "Store",
            },
        )
        self.assertIn("2027-01-12", str(body))
        self.assertEqual(self.sql("SELECT returned_date FROM ppe_issues"), [("",)])

        status, _h, body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "replace",
                "new_issue_id": "PPE-2",
                "specification": "M",
                "issued_date": "2027-01-12",
                "issued_by": "Store",
                "replacement_interval_days": "30",
                "reason": "worn",
            },
        )
        self.assertIn("2027-01-12", str(body))
        self.assertEqual(self.sql("SELECT count(*) FROM ppe_issues"), [(1,)])

        status, _h, _body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "return",
                "returned_date": "2027-01-11",
                "reason": "left",
                "actor": "Store",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT returned_date FROM ppe_issues"),
            [("2027-01-11",)],
        )
