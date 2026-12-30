"""Receiver board: lone-worker check-ins per receiver.

Hand calculation first (README, Lone worker check-ins: HSE
lone-working guidance labelled as such, sets no interval; no
receiver quota or share target is assumed), as of
2027-02-10T12:00:
- Shift S1 worker W1-3948 site A, named contact
  =Mona3948 <b>lead</b>: check-ins 08:00 phone and 09:00 radio
  taken by Mona (as named contact), 13:00 phone taken by Mona
  (after as-of).
- Shift S2 worker W2-3948 site B, named contact Omar3948:
  08:30 phone taken by Mona (for another contact), 09:30 phone
  and 10:30 radio taken by Omar (as named contact), 11:00
  phone taken by Sara3948 (for another contact).
- Shift S3 worker W3-3948 site A, named contact Sara3948,
  withdrawn: 08:15 phone taken by Sara (on withdrawn shift).
Totals: receivers 3, live check-ins 6, as named contact 4, for
another contact 2, on withdrawn shift 1, after as-of 1.
Mona live 3, share 50.00%, workers 2, sites 2, shifts 2,
methods 2, latest W1-3948 180 minutes before. Omar live 2,
share 33.33%, latest W2-3948 90 minutes before. Sara live 1,
share 16.67%, latest W2-3948 60 minutes before.
CSV header + 3 rows, as_of in every row, formula receiver
escaped. Recording an 11:30 check-in on S1 taken by Sara moves
the board: live 7, Sara live 2, share 28.57%.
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
MONA = "=Mona3948 <b>lead</b>"


class ReceiverBoard3948Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO sites(id,name,opened_date) VALUES(?,?,?)",
            [(1, "Site A3948", "2027-01-01"), (2, "Site B3948", "2027-01-01")],
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "W1-3948", "Worker One3948", 1, "2026-06-01"),
                (2, "W2-3948", "Worker Two3948", 2, "2026-06-01"),
                (3, "W3-3948", "Worker Three3948", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()
        s1 = self.schedule(1, 1, MONA)
        self.check_in(s1, "2027-02-10T08:00", "phone3948", MONA)
        self.check_in(s1, "2027-02-10T09:00", "radio3948", MONA)
        self.check_in(s1, "2027-02-10T13:00", "phone3948", MONA)
        s2 = self.schedule(2, 2, "Omar3948")
        self.check_in(s2, "2027-02-10T08:30", "phone3948", MONA)
        self.check_in(s2, "2027-02-10T09:30", "phone3948", "Omar3948")
        self.check_in(s2, "2027-02-10T10:30", "radio3948", "Omar3948")
        self.check_in(s2, "2027-02-10T11:00", "phone3948", "Sara3948")
        s3 = self.schedule(3, 1, "Sara3948")
        self.check_in(s3, "2027-02-10T08:15", "phone3948", "Sara3948")
        self.post_ok(f"/lone-workers/{s3}/withdraw", {"reason": "rota changed3948"})
        self.s1 = s1

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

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
                "location": "Gate3948",
                "task": "Watch3948",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM lone_worker_shifts")[0][0])

    def check_in(self, shift_id: int, at: str, method: str, taken_by: str) -> None:
        self.post_ok(
            f"/lone-workers/{shift_id}/check-in",
            {"checked_at": at, "method": method, "taken_by": taken_by, "note": ""},
        )

    def board(self, query: str = f"?as_of={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/receiver-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Receiver board",
            "receivers: 3",
            "live check-ins: 6",
            "as named contact: 4",
            "for another contact: 2",
            "on withdrawn shift: 1",
            "after as-of: 1",
            "50.00%",
            "33.33%",
            "16.67%",
            "&lt;b&gt;lead&lt;/b&gt;",
            "W1-3948",
            "180 minutes before",
            "90 minutes before",
            "60 minutes before",
            "/receiver-board.csv?as_of=2027-02-10T12%3A00",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/receiver-board.csv?as_of={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3948", text)
        self.check_in(self.s1, "2027-02-10T11:30", "phone3948", "Sara3948")
        moved = self.board()
        self.assertIn("live check-ins: 7", moved)
        self.assertIn("28.57%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no moment is assumed", body)
        self.assertIn("undefined", body)
        bad = self.board("?as_of=2027-13-40T99:99")
        self.assertIn("2027-13-40T99:99", bad)
        self.assertNotIn("live check-ins:", bad)
        _status, _h, text = self.c.request("GET", "/receiver-board.csv")
        self.assertIn("as_of is empty", text)


if __name__ == "__main__":
    unittest.main()
