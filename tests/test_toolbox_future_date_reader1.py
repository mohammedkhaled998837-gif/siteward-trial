"""Toolbox talk happened date typed tomorrow refused.

Hand expectation, today 2027-01-11: a toolbox talk is recorded
with who attended and who was missing, so it is a thing that
happened. A talk_date typed one day late (2027-01-12, the usual
typo) is refused naming the date and today, and nothing is
stored; otherwise tomorrow's roster is frozen as present/missing
before the talk. A talk today records normally: 1 expected,
1 present, 0 missing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxFutureDateReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A1','Ann',1,'2026-06-01')"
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

    def record(self, talk_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": talk_date,
                "topic": "Ladder safety",
                "presenter": "Nadia",
                "notes": "",
                "attendee_1": "1",
            },
        )
        return status, str(body)

    def test_tomorrow_talk_refused_today_records(self) -> None:
        _status, body = self.record("2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_talks"), [(0,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_attendance"), [(0,)])

        status, _body = self.record("2027-01-11")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT talk_date FROM toolbox_talks"), [("2027-01-11",)]
        )
        self.assertEqual(
            self.sql("SELECT employee_id,present FROM toolbox_attendance"),
            [("A1", 1)],
        )
