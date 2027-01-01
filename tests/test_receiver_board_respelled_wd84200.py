"""Receiver board: a respelled receiver is one row, counts stand.

Hand calculation first, as of 2027-02-10T12:00:
- S1 worker W1-84200 site A84200, named contact "Mona 84200":
  08:00 Phone84200 taken by "Mona 84200" (as named contact);
  11:00 "phone84200" taken by "mona  84200" (same receiver and
  method respelled, still the named contact).
- S2 worker W2-84200 site B84200, named contact Omar84200:
  09:30 Radio84200 taken by "MONA 84200" (for another contact);
  10:00 Phone84200 taken by Omar84200 (as named contact).
Receivers 2, live 4, as named 3, for another 1. Mona row: 3 live,
2 as named, 1 for another, 75.00%, 2 workers, 2 sites, 2 shifts,
2 methods, latest W1-84200 60 minutes before. Omar 25.00%.
CSV header + 2 rows. Check-in S2 11:30 by "mOnA 84200": live 5,
receivers still 2, Mona 4 live, 80.00%.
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

ASOF = "2027-02-10T12:00"


class ReceiverBoardRespelledWd84200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO sites(id,name,opened_date) VALUES(?,?,?)",
            [(1, "Site A84200", "2027-01-01"), (2, "Site B84200", "2027-01-01")],
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "W1-84200", "Worker One84200", 1, "2026-06-01"),
                (2, "W2-84200", "Worker Two84200", 2, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()
        s1 = self.schedule(1, 1, "Mona 84200")
        self.check_in(s1, "2027-02-10T08:00", "Phone84200", "Mona 84200")
        self.check_in(s1, "2027-02-10T11:00", "phone84200", "mona  84200")
        self.s2 = self.schedule(2, 2, "Omar84200")
        self.check_in(self.s2, "2027-02-10T09:30", "Radio84200", "MONA 84200")
        self.check_in(self.s2, "2027-02-10T10:00", "Phone84200", "Omar84200")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def schedule(self, worker_id: int, site_id: int, contact: str) -> int:
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": str(worker_id),
                "site_id": str(site_id),
                "work_date": "2027-02-10",
                "start_time": "07:00",
                "end_time": "15:00",
                "interval_minutes": "60",
                "contact_name": contact,
                "location": "Gate84200",
                "task": "Watch84200",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM lone_worker_shifts")[0][0])

    def check_in(self, shift_id: int, at: str, method: str, taken_by: str) -> None:
        self.post_ok(
            f"/lone-workers/{shift_id}/check-in",
            {"checked_at": at, "method": method, "taken_by": taken_by, "note": ""},
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/receiver-board?as_of={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_receiver_is_one_row(self) -> None:
        body = self.board()
        for needle in (
            "receivers: 2",
            "live check-ins: 4",
            "as named contact: 3",
            "for another contact: 1",
            "3 live · 2 as named contact · 1 for another contact",
            "2 workers · 2 sites · 2 shifts · 2 methods",
            "75.00%",
            "25.00%",
            "60 minutes before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 84200"), 1)
        self.assertNotIn("mona  84200", body)
        status, _h, text = self.c.request("GET", f"/receiver-board.csv?as_of={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 84200"), 1)
        self.check_in(self.s2, "2027-02-10T11:30", "Radio84200", "mOnA 84200")
        moved = self.board()
        for needle in (
            "receivers: 2",
            "live check-ins: 5",
            "4 live · 2 as named contact · 2 for another contact",
            "80.00%",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
