"""A lone safe return before the last check-in is refused.

Hand expectation first: today 2027-01-11, Ann0851G8 works alone
08:00-16:00 at Alpha0851G8 (opened 2026-12-01), interval 60
minutes, so 8 expected slots (09:00 to 16:00 hourly). Check-ins
recorded 09:00 and 15:00: check-ins = 2. A safe return typed
14:00, one hour before she last checked in, is refused naming
the 15:00 check-in; returned_at stays empty and check-ins stay
2. A return at 15:00, the last check-in minute itself, stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneReturnBeforeCheckinWatchdog0851G8Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) "
            "VALUES(1,'Alpha0851G8','2026-12-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'W0851G8','Ann0851G8',1,'2026-06-01')"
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

    def test_return_before_last_checkin_refused(self) -> None:
        status, _h, body = self.c.post(
            "/lone-workers",
            {
                "worker_id": "1",
                "site_id": "1",
                "work_date": "2027-01-11",
                "start_time": "08:00",
                "end_time": "16:00",
                "interval_minutes": "60",
                "contact_name": "Nadia0851G8",
                "location": "North gate",
                "task": "Gate watch",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        shift = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        for moment in ("2027-01-11T09:00", "2027-01-11T15:00"):
            status, _h, body = self.c.post(
                f"/lone-workers/{shift}/check-in",
                {
                    "checked_at": moment,
                    "method": "phone",
                    "taken_by": "Nadia0851G8",
                    "note": "",
                },
            )
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(2,)])

        status, _h, body = self.c.post(
            f"/lone-workers/{shift}/close",
            {"returned_at": "2027-01-11T14:00", "reason": "Back at base"},
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2027-01-11T14:00", body)
        self.assertIn("2027-01-11T15:00", body)
        self.assertEqual(
            self.sql("SELECT returned_at FROM lone_worker_shifts"), [("",)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(2,)])

        status, _h, body = self.c.post(
            f"/lone-workers/{shift}/close",
            {"returned_at": "2027-01-11T15:00", "reason": "Back at base"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT returned_at FROM lone_worker_shifts"),
            [("2027-01-11T15:00",)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(2,)])


if __name__ == "__main__":
    unittest.main()
