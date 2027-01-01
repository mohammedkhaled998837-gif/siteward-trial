"""Lone shift interval longer than the shift never comes due.

Hand calculation first (today 2027-04-15): a lone shift
2027-04-16 08:00-10:00 is 120 minutes long. An entered interval
of 121 minutes puts the first check-in due 10:01, after the shift
ends, so expected slots 0 and missed 0 forever — the worker is
alone two hours with no check-in ever due. Scheduling it is
refused naming interval 121, shift length 120 and first due
10:01, and nothing is saved. An interval of exactly 120 stands:
the only check-in is due 10:00. A shift stored before the fix
with interval 121, withdrawn, is not restored into the same
silent state.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneIntervalPastShiftMain1310s5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) "
            "VALUES(1,'Alpha1310s5','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A1310s5','Ann1310s5',1,'2026-06-01')"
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

    def schedule(self, interval: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/lone-workers",
            {
                "worker_id": "1",
                "site_id": "1",
                "work_date": "2027-04-16",
                "start_time": "08:00",
                "end_time": "10:00",
                "interval_minutes": interval,
                "contact_name": "Nadia1310s5",
                "location": "North gate1310s5",
                "task": "Gate watch1310s5",
            },
        )
        return status, str(body)

    def test_interval_past_shift_end_refused_exact_length_stands(self) -> None:
        status, body = self.schedule("121")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("121", body)
        self.assertIn("120", body)
        self.assertIn("10:01", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lone_worker_shifts WHERE withdrawn=0"),
            [(0,)],
        )

        status, body = self.schedule("120")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT interval_minutes FROM lone_worker_shifts WHERE withdrawn=0"
            ),
            [(120,)],
        )
        status, _h, body = self.c.request(
            "GET", "/lone-workers/1?as_of=2027-04-16T10:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Met 0, missed 1, not yet due 0", body)

        # Stored before the fix, withdrawn: restore refuses too.
        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE lone_worker_shifts SET interval_minutes=121, "
            "withdrawn=1, withdraw_reason='entered twice1310s5' WHERE id=1"
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/lone-workers/1/restore", {"reason": "roster confirmed1310s5"}
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("121", body)
        self.assertIn("120", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM lone_worker_shifts WHERE id=1"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
