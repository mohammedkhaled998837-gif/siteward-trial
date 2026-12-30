"""A lone-worker check-in or safe return dated tomorrow is refused.

Hand expectation first. Today is 2027-01-06 and Ann works alone
08:00-12:00 that day. A check-in typed 2027-01-07 09:00 (tomorrow,
the usual one-day typo) has not happened, so it is refused by name
and no check-in is saved. A safe return typed 2027-01-07 12:00 is
refused the same way and the shift stays open, so the real check-in
2027-01-06 09:00 and the real return 2027-01-06 12:00 still record.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneFutureMomentReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 6)))
        self.c.request("GET", "/settings")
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

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_tomorrow_checkin_and_return_refused(self):
        status, _h, body = self.c.post(
            "/lone-workers",
            {
                "worker_id": "1",
                "site_id": "1",
                "work_date": "2027-01-06",
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadia",
                "location": "North gate",
                "task": "Gate watch",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        shift = self.sql("SELECT id FROM lone_worker_shifts")[0][0]

        status, _h, body = self.c.post(
            f"/lone-workers/{shift}/check-in",
            {
                "checked_at": "2027-01-07T09:00",
                "method": "phone",
                "taken_by": "Nadia",
                "note": "",
            },
        )
        self.assertIn("after today", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(0,)])

        status, _h, body = self.c.post(
            f"/lone-workers/{shift}/close",
            {"returned_at": "2027-01-07T12:00", "reason": "Back at base"},
        )
        self.assertIn("after today", body)
        self.assertEqual(
            self.sql("SELECT returned_at FROM lone_worker_shifts"), [("",)]
        )

        status, _h, body = self.c.post(
            f"/lone-workers/{shift}/check-in",
            {
                "checked_at": "2027-01-06T09:00",
                "method": "phone",
                "taken_by": "Nadia",
                "note": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            f"/lone-workers/{shift}/close",
            {"returned_at": "2027-01-06T12:00", "reason": "Back at base"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(1,)])
        self.assertEqual(
            self.sql("SELECT returned_at FROM lone_worker_shifts"),
            [("2027-01-06T12:00",)],
        )
