"""Issuing a month that has not finished is refused (real-day).

Hand expectation, today 2027-01-15: January is still running,
so issuing (freezing) the January monthly report is refused
naming the period end 2027-01-31 and today, and nothing is
stored; the finished December 2026 month issues normally.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IssueUnfinishedMonthReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO settings(key,value) VALUES('safety_manager_name','Sara')"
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

    def test_unfinished_month_refused_finished_issues(self) -> None:
        status, _h, body = self.c.post(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        self.assertIn("2027-01-31", str(body))
        self.assertIn("2027-01-15", str(body))
        self.assertEqual(self.sql("SELECT count(*) FROM issued_reports"), [(0,)])

        status, _h, _body = self.c.post(
            "/reports/issue",
            {"start": "2026-12-01", "end": "2026-12-31", "reason": ""},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT count(*) FROM issued_reports"), [(1,)])
