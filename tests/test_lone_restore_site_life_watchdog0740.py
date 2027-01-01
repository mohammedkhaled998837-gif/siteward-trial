"""Lone shift restored outside site life (watchdog0740).

Hand calculation first (today 2027-01-11): Alpha0740 opened
2026-12-01, Sara0740 alone 2027-01-09 08:00-12:00, interval 60,
slots due 09:00, 10:00, 11:00, 12:00 = 4 missed with no check-ins.
The shift is withdrawn, then Alpha0740 closes 2027-01-08 (a
withdrawn shift does not block closure). Restoring it is refused
naming Alpha0740 and 2027-01-08; it stays withdrawn, live shifts at
Alpha0740 stay 0 and the CSV writes 0 rows for it. Control:
Beta0740 opened 2026-12-01, Omar0740 alone 2027-01-07 08:00-10:00,
interval 60, slots 09:00 and 10:00 = 2 missed; withdrawn, Beta0740
closes 2027-01-08, restore stands (inside site life): live shifts
at Beta0740 = 1 and the CSV writes its 2 missed rows.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneRestoreSiteLifeWatchdog0740Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0740", "Beta0740"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'S0740','Sara0740',1,'2026-06-01'),"
            "(2,'O0740','Omar0740',2,'2026-06-01')"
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def shift(
        self, worker_id: str, site_id: str, work_date: str, end_time: str
    ) -> dict[str, str]:
        return {
            "worker_id": worker_id,
            "site_id": site_id,
            "work_date": work_date,
            "start_time": "08:00",
            "end_time": end_time,
            "interval_minutes": "60",
            "contact_name": "Nadia0740",
            "location": "Gate0740",
            "task": "Gate watch0740",
        }

    def csv_rows(self) -> list[dict[str, str]]:
        status, _h, body = self.c.request(
            "GET", "/lone-workers.csv?as_of=2027-01-11T09:00"
        )
        self.assertTrue(status.startswith("200"), status)
        return list(csv.DictReader(io.StringIO(body)))

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        self.post_ok("/lone-workers", self.shift("1", "1", "2027-01-09", "12:00"))
        self.post_ok("/lone-workers/1/withdraw", {"reason": "entered twice0740"})
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0740"},
        )
        status, _h, body = self.c.post(
            "/lone-workers/1/restore", {"reason": "roster confirmed0740"}
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0740", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM lone_worker_shifts "
                "WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )
        self.assertEqual(
            [r for r in self.csv_rows() if r["full_name"] == "Sara0740"], []
        )

        self.post_ok("/lone-workers", self.shift("2", "2", "2027-01-07", "10:00"))
        self.post_ok("/lone-workers/2/withdraw", {"reason": "entered twice0740"})
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0740"},
        )
        self.post_ok("/lone-workers/2/restore", {"reason": "roster confirmed0740"})
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM lone_worker_shifts "
                "WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )
        rows = [r for r in self.csv_rows() if r["full_name"] == "Omar0740"]
        self.assertEqual([r["status"] for r in rows], ["missed", "missed"])


if __name__ == "__main__":
    unittest.main()
