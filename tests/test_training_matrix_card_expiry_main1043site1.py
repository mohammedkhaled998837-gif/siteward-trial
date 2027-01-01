"""The training matrix and matrix board cap a cell at the record's
card/OSHA expiry, not only at training date + entered interval.

Hand calculation first (today pinned 2027-01-11):
- Mona1043S1 (W1043S1) Fall protection trained 2026-06-01,
  card_expiry 2027-01-10. Omar1043S1 (W1043S2) Scaffold awareness
  trained 2026-06-01, owner_review 2027-01-10.
- Requirements: Fall protection interval 365, Scaffold awareness
  interval 365. Interval expiry both 2026-06-01 + 365 = 2027-06-01.
- Cells 2 workers x 2 topics = 4. Mona/Fall: card 2027-01-10 <
  today 2027-01-11, so expired, expiry shown 2027-01-10 (not
  2027-06-01). Omar/Scaffold: owner review does not cap, current,
  expiry 2027-06-01. Mona/Scaffold and Omar/Fall missing.
  Totals: current 1, expired 1, missing 2, coverage 1/4 = 25.00%.
- Matrix CSV: Mona/Fall row expiry 2027-01-10 state expired;
  Omar/Scaffold row expiry 2027-06-01 state current.
- Matrix board asof 2027-01-11: topics 2, workers 2, cells 4,
  current 1, expired 1, missing 2, coverage 25.00%,
  oldest expired Mona1043S1 Fall protection (2027-01-10),
  next expiry Scaffold awareness (2027-06-01).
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


class TrainingMatrixCardExpiryTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id, full_name) VALUES (?,?)",
            [("W1043S1", "Mona1043S1"), ("W1043S2", "Omar1043S1")],
        )
        conn.executemany(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind, expiry_or_review_date)"
            " VALUES (?,?,?,?,?,?)",
            [
                (
                    "T1043S1",
                    "W1043S1",
                    "Fall protection",
                    "2026-06-01",
                    "card_expiry",
                    "2027-01-10",
                ),
                (
                    "T1043S2",
                    "W1043S2",
                    "Scaffold awareness",
                    "2026-06-01",
                    "owner_review",
                    "2027-01-10",
                ),
            ],
        )
        conn.commit()
        conn.close()
        for requirement_id, topic in (
            ("TR-1043S1", "Fall protection"),
            ("TR-1043S2", "Scaffold awareness"),
        ):
            self.post_ok(
                "/training-matrix",
                {
                    "requirement_id": requirement_id,
                    "topic": topic,
                    "interval_days": "365",
                    "basis": "Site training plan1043s1",
                    "decided_by": "Manager1043S1",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(
            str(status).startswith(("200", "303")), (path, status, body[-400:])
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(str(status).startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_card_expiry_caps_matrix_and_board(self) -> None:
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 4", body)
        self.assertIn("current: 1", body)
        self.assertIn("expired: 1", body)
        self.assertIn("missing: 2", body)
        self.assertIn("coverage: 25.00%", body)
        self.assertIn("2027-01-10", body)

        rows: list[dict[str, Any]] = list(
            csv.DictReader(io.StringIO(self.get_ok("/training-matrix.csv")))
        )
        self.assertEqual(len(rows), 4)
        by_cell = {(r["employee_id"], r["topic"]): r for r in rows}
        mona_fall = by_cell[("W1043S1", "Fall protection")]
        self.assertEqual(mona_fall["expiry"], "2027-01-10")
        self.assertEqual(mona_fall["state"], "expired")
        omar_scaffold = by_cell[("W1043S2", "Scaffold awareness")]
        self.assertEqual(omar_scaffold["expiry"], "2027-06-01")
        self.assertEqual(omar_scaffold["state"], "current")

        board = self.get_ok("/matrix-board?asof=2027-01-11")
        self.assertIn("topics: 2", board)
        self.assertIn("workers: 2", board)
        self.assertIn("cells: 4", board)
        self.assertIn("current: 1", board)
        self.assertIn("expired: 1", board)
        self.assertIn("missing: 2", board)
        self.assertIn("coverage: 25.00%", board)
        self.assertIn("oldest expired: Mona1043S1 Fall protection (2027-01-10)", board)
        self.assertIn("next expiry: Scaffold awareness (2027-06-01)", board)


if __name__ == "__main__":
    unittest.main()
