"""Lone-worker check-in interval written as a huge number.

Hand calculation first (today 2027-01-11): a shift 08:00-12:00
with a 60-minute interval has check-ins due 09:00, 10:00, 11:00
and 12:00, so as of 12:00 with none recorded: met 0, missed 4,
not yet due 0.
- Interval written as 5000 zeros before 60 is the number 60.
- Interval written as 5000 Arabic-Indic zeros before the
  Arabic-Indic digits for 60 is also 60.
- A superscript two, an Arabic-Indic zero, 5000 nines and
  99999999999 minutes (first due date past the calendar) are not
  a usable interval: each is refused naming the interval, and
  no shift is saved for any of them.
- A shift stored before the fix with interval 99999999999 has
  its first due time after the 12:00 end, so it has no expected
  slots: met 0, missed 0, not yet due 0, and the list, detail
  and CSV read it instead of crashing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneIntervalWrittenReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "A1", "Ann", 1, "2026-06-01"),
                (2, "B2", "Bob", 1, "2026-06-01"),
            ],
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

    def schedule(
        self, worker_id: str, work_date: str, interval: str
    ) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/lone-workers",
            {
                "worker_id": worker_id,
                "site_id": "1",
                "work_date": work_date,
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": interval,
                "contact_name": "Nadia",
                "location": "North gate",
                "task": "Gate watch",
            },
        )
        return status, str(body)

    def test_written_interval_read_by_value(self) -> None:
        status, body = self.schedule("1", "2027-01-06", "0" * 5000 + "60")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.schedule("2", "2027-01-07", "٠" * 5000 + "٦٠")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT worker_id, interval_minutes FROM lone_worker_shifts ORDER BY id"
            ),
            [(1, 60), (2, 60)],
        )
        status, _h, body = self.c.request(
            "GET", "/lone-workers/1?as_of=2027-01-06T12:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Met 0, missed 4, not yet due 0", body)

        for interval in ("²", "٠", "9" * 5000, "99999999999"):
            status, body = self.schedule("1", "2027-01-08", interval)
            self.assertTrue(status.startswith("200"), (interval[:20], status))
            self.assertIn("interval", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_shifts"), [(2,)])

        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE lone_worker_shifts SET interval_minutes=99999999999 WHERE id=2"
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.request(
            "GET", "/lone-workers/2?as_of=2027-01-07T12:00"
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Met 0, missed 0, not yet due 0", body)
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2027-01-07T12:00")
        self.assertTrue(status.startswith("200"), status)
        status, _h, body = self.c.request(
            "GET", "/lone-workers.csv?as_of=2027-01-07T12:00"
        )
        self.assertTrue(status.startswith("200"), status)


if __name__ == "__main__":
    unittest.main()
