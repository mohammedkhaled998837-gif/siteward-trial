"""Matrix board at month close: a worker hired next month is not missing.

Hand calculation first (real workday, month closing): read the
board as of 2027-01-31. W1 hired 2026-06-01, trained Fall
2026-06-01 on a 365-day interval -> expiry 2027-06-01, current.
W2 hired 2027-02-15, after the as-of date: not employed then,
so no cell and not missing. Board: workers 1, cells 1,
current 1, expired 0, missing 0, coverage 100.00%. CSV row
workers 1, current 1, missing 0, coverage 100.00%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class MatrixBoardNotYetHiredReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id, full_name, hire_date) VALUES (?,?,?)",
            [
                ("W1", "Ann", "2026-06-01"),
                ("W2", "Bob", "2027-02-15"),
            ],
        )
        conn.execute(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES (?,?,?,?,?)",
            ("T1", "W1", "Fall", "2026-06-01", "owner_review"),
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/training-matrix",
            {
                "requirement_id": "TR-FALL",
                "topic": "Fall",
                "interval_days": "365",
                "basis": "plan",
                "decided_by": "Manager",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_worker_hired_after_asof_is_not_missing(self) -> None:
        status, _h, body = self.c.request("GET", "/matrix-board?asof=2027-01-31")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("workers: 1", body)
        self.assertIn("cells: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("missing: 0", body)
        self.assertIn("coverage: 100.00%", body)
        status, _h, body = self.c.request("GET", "/matrix-board.csv?asof=2027-01-31")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2027-01-31,Fall,365,plan,1,1,0,0,100.00%", body)


if __name__ == "__main__":
    unittest.main()
