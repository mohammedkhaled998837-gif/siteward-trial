"""Same lone shift resubmitted with the time written another way.

Hand calculation first (today 2027-01-11):
- Ann28000 alone 2027-01-10 08:00-12:00, interval 60 minutes:
  slots due 09:00, 10:00, 11:00, 12:00 (4 slots), live shifts 1.
- Resubmit the same shift with start written 08:00:00, end 12:00:00
  and interval 060: refused naming the standing shift, live 1.
- A different shift 13:00-17:00 the same day: accepted, live 2.
- Withdraw the first (entered twice28000) and re-record the
  08:00:00 shift: accepted, live 2, withdrawn 1. Restoring the first
  is refused naming the standing one, live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneDuplicateTimeWd28000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha28000','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A28000','Ann28000',1,'2026-06-01')"
        )
        conn.commit()
        conn.close()
        self.shift = {
            "worker_id": "1",
            "site_id": "1",
            "work_date": "2027-01-10",
            "start_time": "08:00",
            "end_time": "12:00",
            "interval_minutes": "60",
            "contact_name": "Nadia28000",
            "location": "Gate28000",
            "task": "Gate watch28000",
        }
        self.post_ok("/lone-workers", self.shift)
        self.first_id = self.live_ids()[0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))

    def live_ids(self) -> list[int]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT id FROM lone_worker_shifts WHERE withdrawn=0 ORDER BY id"
        ).fetchall()
        conn.close()
        return [r[0] for r in rows]

    def test_respelled_time_is_the_same_shift(self) -> None:
        self.assertEqual(self.live_ids(), [self.first_id])
        again = dict(
            self.shift,
            start_time="08:00:00",
            end_time="12:00:00",
            interval_minutes="060",
        )
        status, _h, body = self.c.post("/lone-workers", again)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Ann28000", body)
        self.assertIn(f"#{self.first_id}", body)
        self.assertEqual(self.live_ids(), [self.first_id])

        later = dict(self.shift, start_time="13:00", end_time="17:00")
        self.post_ok("/lone-workers", later)
        self.assertEqual(len(self.live_ids()), 2)

        self.post_ok(
            f"/lone-workers/{self.first_id}/withdraw",
            {"reason": "entered twice28000"},
        )
        self.post_ok("/lone-workers", again)
        self.assertEqual(len(self.live_ids()), 2)

        status, _h, body = self.c.post(
            f"/lone-workers/{self.first_id}/restore",
            {"reason": "roster confirmed28000"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Ann28000", body)
        self.assertEqual(len(self.live_ids()), 2)


if __name__ == "__main__":
    unittest.main()
