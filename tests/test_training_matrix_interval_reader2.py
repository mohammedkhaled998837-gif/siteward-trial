"""Training matrix refresher interval written as a huge number.

Hand calculation first (today 2026-12-30):
- W1 trained Fall protection 2026-06-01. An interval written as
  5000 zeros before 365 is the number 365, so it records 365 and
  the cell expiry is 2026-06-01 + 365 days = 2027-06-01, current.
- A superscript two, an Arabic-Indic zero, 5000 nines and
  99999999 days are not a usable interval: each is refused naming
  interval_days, and no requirement is saved for any of them.
- A requirement stored before the fix with interval 99999999 and
  W1 trained First aid 2026-01-20 still reads on the matrix: the
  expiry is past the calendar, shown as after 9999-12-31, current,
  instead of crashing the page that would correct it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class TrainingMatrixIntervalReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name) VALUES (?,?)",
            ("W1", "Ann Reader"),
        )
        conn.executemany(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES (?,?,?,?,?)",
            [
                ("T1", "W1", "Fall protection", "2026-06-01", "owner_review"),
                ("T2", "W1", "First aid", "2026-01-20", "owner_review"),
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

    def post(self, interval: str, suffix: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/training-matrix",
            {
                "requirement_id": f"TR-{suffix}",
                "topic": f"Topic {suffix}",
                "interval_days": interval,
                "basis": "Site training plan",
                "decided_by": "Manager",
            },
        )
        return str(status), str(body)

    def test_written_interval_reads_or_refuses_by_name(self) -> None:
        status, _h, _b = self.c.post(
            "/training-matrix",
            {
                "requirement_id": "TR-FALL",
                "topic": "Fall protection",
                "interval_days": "0" * 5000 + "365",
                "basis": "Site training plan",
                "decided_by": "Manager",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertEqual(
            self.sql("SELECT interval_days FROM training_requirements"), [(365,)]
        )
        status, _h, body = self.c.request("GET", "/training-matrix")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-06-01", body)
        self.assertIn("current", body)
        for suffix, interval in (
            ("SUPER", "²"),
            ("ZERO", "٠"),
            ("NINES", "9" * 5000),
            ("HUGE", "99999999"),
        ):
            status, body = self.post(interval, suffix)
            self.assertFalse(status.startswith("500"), (suffix, status))
            self.assertIn("interval_days", body, suffix)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_requirements"), [(1,)])
        # Stored before the fix: the matrix must still read.
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO training_requirements(requirement_id, topic,"
            " interval_days, basis, decided_by) VALUES (?,?,?,?,?)",
            ("TR-FIRST", "First aid", 99999999, "Site training plan", "Manager"),
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.request("GET", "/training-matrix")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("after 9999-12-31", body)


if __name__ == "__main__":
    unittest.main()
