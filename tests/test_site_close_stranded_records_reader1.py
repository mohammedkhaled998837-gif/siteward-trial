"""Closing a site must not strand its dated records.

Hand expectation, today 2027-01-15: Alpha has a toolbox talk
2027-01-10, a committee meeting 2027-01-11 and a drill
2027-01-12, all things that happened at the site and none of
which could be recorded dated after a closure. Closing Alpha
on 2027-01-05 would leave all three dated after closure, so it
is refused naming the latest (drill 2027-01-12) and nothing is
saved; closing on 2027-01-12 records normally.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteCloseStrandedRecordsReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha','2026-01-05')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A1','Ann',1,'2026-06-01')"
        )
        conn.execute(
            "INSERT INTO committee_meetings(meeting_id,site_id,meeting_date,"
            "chair,cadence_days) VALUES('M1',1,'2027-01-11','Nadia',30)"
        )
        conn.execute(
            "INSERT INTO emergency_drills(drill_id,site_id,drill_date,kind,"
            "conducted_by,scenario,assembly_point,evacuation_seconds,"
            "expected_headcount,accounted_headcount,cadence_days) "
            "VALUES('D1',1,'2027-01-12','fire','Nadia','alarm','gate',"
            "120,1,1,90)"
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-10",
                "topic": "Ladder safety",
                "presenter": "Nadia",
                "notes": "",
                "attendee_1": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_close_before_records_refused_close_after_records(self) -> None:
        _status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-05", "closure_reason": "finished"},
        )
        self.assertIn("2027-01-12", str(body))
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])

        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-12", "closure_reason": "finished"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-12",)],
        )
