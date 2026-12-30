"""Lone-worker schedule worker_id/site_id written as huge numbers.

Hand expectation first (today 2027-01-11, worker 1 Ann at site 1
Alpha, shift 08:00-12:00 every 60 minutes):
- worker_id written as 5000 zeros before 1 is worker 1, and
  site_id written as 5000 Arabic-Indic zeros before the
  Arabic-Indic digit for 1 is site 1: the shift is saved for
  worker 1 at site 1.
- A superscript two as worker_id, 5000 nines as worker_id, a
  superscript two as site_id and 5000 nines as site_id name no
  recorded worker or site: each is refused by name ("Choose the
  lone worker" / "Choose a site") and no further shift is saved.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneIdsWrittenReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def schedule(self, worker_id: str, site_id: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/lone-workers",
            {
                "worker_id": worker_id,
                "site_id": site_id,
                "work_date": "2027-01-06",
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadia",
                "location": "North gate",
                "task": "Gate watch",
            },
        )
        return status, str(body)

    def test_written_ids_read_by_value(self) -> None:
        status, body = self.schedule("0" * 5000 + "1", "٠" * 5000 + "١")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT worker_id, site_id FROM lone_worker_shifts"),
            [(1, 1)],
        )
        for worker_id, site_id, wording in (
            ("²", "1", "Choose the lone worker"),
            ("9" * 5000, "1", "Choose the lone worker"),
            ("1", "²", "Choose a site"),
            ("1", "9" * 5000, "Choose a site"),
        ):
            status, body = self.schedule(worker_id, site_id)
            self.assertTrue(status.startswith("200"), (worker_id[:20], status))
            self.assertIn(wording, body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_shifts"), [(1,)])


if __name__ == "__main__":
    unittest.main()
