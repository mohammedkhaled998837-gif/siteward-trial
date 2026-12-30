"""Missed lone check-ins must not stop at the latest 100 shifts.

Hand calculation first. One old shift 2026-12-01 08:00-10:00 with
the manager-entered interval of 60 minutes has check-ins due 09:00
and 10:00 (2 slots). No check-in and no safe return, so as of
2026-12-03 12:00 both slots are missed: missed = 2, at OldPlace4552.
100 newer withdrawn shifts on 2026-12-02 fill the scheduled list's
latest-100 display, but withdrawn shifts count for nothing and the
old missed shift must still appear in the missed table. The page
must not say "No missed check-ins".
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneMissedCap4552Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha4552','2026-01-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A4552','Ann4552',1,'2026-06-01')"
        )
        conn.execute(
            "INSERT INTO lone_worker_shifts(worker_id,site_id,work_date,"
            "start_time,end_time,interval_minutes,contact_name,location,"
            "created_date) VALUES(1,1,'2026-12-01','08:00','10:00',60,"
            "'Nadia4552','OldPlace4552','2026-11-30')"
        )
        conn.executemany(
            "INSERT INTO lone_worker_shifts(worker_id,site_id,work_date,"
            "start_time,end_time,interval_minutes,contact_name,location,"
            "withdrawn,withdraw_reason,created_date) VALUES(1,1,"
            "'2026-12-02','08:00','10:00',60,'Nadia4552','NewPlace4552',"
            "1,'Rota changed4552','2026-11-30')",
            [()] * 100,
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_old_missed_shift_shows_past_latest_100(self):
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2026-12-03T12:00")
        self.assertTrue(status.startswith("200"), status)
        # Scheduled display stays capped and says so.
        self.assertIn("Showing latest 100 of 101", body)
        # Both missed slots of the old shift are named.
        self.assertIn("OldPlace4552", body)
        self.assertIn("2026-12-01 09:00", body)
        self.assertIn("2026-12-01 10:00", body)
        self.assertNotIn("No missed check-ins", body)


if __name__ == "__main__":
    unittest.main()
