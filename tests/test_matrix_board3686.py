"""Matrix board: required-topic coverage per topic at a date.

Hand calculation first (as-of 2027-02-10), manager intervals:
- =Fall3686, 365 days: W1 trained 2026-06-01 -> expiry
  2027-06-01 current; W2 trained 2025-12-01 -> expiry
  2026-12-01 expired; W3 trained 2027-03-01, after the
  as-of, so missing then and the record counted apart.
- First aid3686, 730 days: W1 trained 2026-01-20 -> expiry
  2028-01-20 current; W2 no record missing; W3 trained
  2024-02-15 -> expiry 2026-02-14 expired.
- Old3686 requirement withdrawn: apart, no cells.
Board: topics 2, workers 3, cells 6, current 2, expired 2,
missing 2, coverage 33.33%; each topic 1/1/1 = 33.33%.
Oldest expired <Cid3686> First aid3686 expiry 2026-02-14;
next expiry =Fall3686 2027-06-01. Withdrawn requirements 1,
records after as-of 1.
Correcting the fall interval 365 -> 180 on the matrix screen
moves the board: W1 expiry 2026-11-28 expired, so current 1,
expired 3, missing 2, coverage 16.67%.
CSV: header + 2 topic rows, as-of in every row, formula topic
and basis escaped. No as-of: recorded counts only, coverage
undefined, CSV refused naming asof. Bad as-of named, no counts.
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


class MatrixBoard3686Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id, full_name) VALUES (?,?)",
            [("W1", "Ann3686"), ("W2", "Bob3686"), ("W3", "<Cid3686>")],
        )
        conn.executemany(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES (?,?,?,?,?)",
            [
                ("T1", "W1", "=Fall3686", "2026-06-01", "owner_review"),
                ("T2", "W2", "=fall3686", "2025-12-01", "owner_review"),
                ("T3", "W3", "=Fall3686", "2027-03-01", "owner_review"),
                ("T4", "W1", "First aid3686", "2026-01-20", "owner_review"),
                ("T5", "W3", "First aid3686", "2024-02-15", "owner_review"),
            ],
        )
        conn.commit()
        conn.close()
        self.require("TR-FALL3686", "=Fall3686", "365", "=plan3686")
        self.require("TR-FIRST3686", "First aid3686", "730", "Plan3686")
        self.require("TR-OLD3686", "Old3686", "90", "Plan3686")
        old_pk = self.sql(
            "SELECT id FROM training_requirements WHERE requirement_id='TR-OLD3686'"
        )[0][0]
        self.post_ok(f"/training-matrix/{old_pk}/withdraw", {"reason": "retired3686"})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def require(self, rid: str, topic: str, days: str, basis: str) -> None:
        self.post_ok(
            "/training-matrix",
            {
                "requirement_id": rid,
                "topic": topic,
                "interval_days": days,
                "basis": basis,
                "decided_by": "Manager3686",
            },
        )

    def test_board_counts_move_and_csv(self) -> None:
        body = self.get_ok("/matrix-board?asof=2027-02-10")
        for needle in (
            "topics: 2",
            "workers: 3",
            "cells: 6",
            "current: 2",
            "expired: 2",
            "missing: 2",
            "coverage: 33.33%",
            "withdrawn requirements: 1",
            "records after as-of: 1",
            "oldest expired: &lt;Cid3686&gt; First aid3686 (2026-02-14)",
            "next expiry: =Fall3686 (2027-06-01)",
            'href="/matrix-board"',
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<Cid3686>", body)

        fall_pk = self.sql(
            "SELECT id FROM training_requirements WHERE requirement_id='TR-FALL3686'"
        )[0][0]
        self.post_ok(
            f"/training-matrix/{fall_pk}/correct",
            {
                "topic": "=Fall3686",
                "interval_days": "180",
                "basis": "=plan3686",
                "reason": "shorter3686",
            },
        )
        body = self.get_ok("/matrix-board?asof=2027-02-10")
        self.assertIn("current: 1", body)
        self.assertIn("expired: 3", body)
        self.assertIn("coverage: 16.67%", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok("/matrix-board.csv?asof=2027-02-10")))
        )
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r[0] == "2027-02-10" for r in rows[1:]))
        self.assertIn("'=Fall3686", [r[1] for r in rows[1:]])
        self.assertIn("'=plan3686", [r[3] for r in rows[1:]])

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/matrix-board")
        self.assertIn("topics: 2", body)
        self.assertIn("workers: 3", body)
        self.assertIn("coverage: undefined", body)
        body = self.get_ok("/matrix-board.csv")
        self.assertIn("asof", body)
        body = self.get_ok("/matrix-board?asof=2027-99-99")
        self.assertIn("2027-99-99", body)
        self.assertNotIn("cells:", body)


if __name__ == "__main__":
    unittest.main()
