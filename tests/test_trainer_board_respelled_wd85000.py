"""Trainer board: a respelled trainer is one row, counts stand.

Hand calculation first, as of 2027-02-10, horizon 30:
- "Mona 85000": TR-85000A worker "W1 85000", topic "Fall 85000",
  expiry 2027-01-15, expired, oldest 26 days.
- Same trainer respelled "mona  85000": TR-85000B worker
  "w1  85000", topic "fall  85000", expiry 2027-09-01, current.
  One row: live 2, expired 1, current 1, share 50.00%,
  topics 1, workers 1.
- Omar85000: TR-85000C current to 2027-12-01, live 1, 100.00%.
Totals: trainers 2, live 3, expired 1, current 2, share 66.67%.
CSV header + 2 rows, "Mona 85000" once. Withdrawing TR-85000A
from its screen: live 2, expired 0, share 100.00%, trainers 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_gfci_board3529 import SITE
from tests.test_import_form_bugs import Client

QUERY = "?asof=2027-02-10&horizon_days=30"


class TrainerBoardRespelledWd85000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        status, _h, body = self.c.post("/sites", {"name": "Site A85000", **SITE})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name, site_id) VALUES(?,?,1)",
            ("W1 85000", "Worker 85000"),
        )
        records = [
            (
                "TR-85000A",
                "W1 85000",
                "Fall 85000",
                "Mona 85000",
                "2026-01-15",
                "2027-01-15",
            ),
            (
                "TR-85000B",
                "w1  85000",
                "fall  85000",
                "mona  85000",
                "2026-09-01",
                "2027-09-01",
            ),
            (
                "TR-85000C",
                "W1 85000",
                "Heat85000",
                "Omar85000",
                "2026-12-01",
                "2027-12-01",
            ),
        ]
        for record_id, worker, topic, trainer, trained, expiry in records:
            conn.execute(
                "INSERT INTO training_records(record_id, worker_id, "
                "topic, standard, training_date, trainer_or_evaluator, "
                "expiry_kind, expiry_or_review_date, trigger_event, "
                "trigger_date, evidence, withdrawn, superseded_by) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    record_id,
                    worker,
                    topic,
                    "1926.503",
                    trained,
                    trainer,
                    "osha_calendar",
                    expiry,
                    "",
                    "",
                    "card85000",
                    0,
                    "",
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/trainer-board{QUERY}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_trainer_is_one_row(self) -> None:
        body = self.board()
        for needle in (
            "trainers: 2",
            "live: 3",
            "expired: 1",
            "current: 2",
            "in-date share: 66.67%",
            "2 live · 1 expired · 0 trigger-due · 0 expiring · 1 current",
            "50.00%",
            "100.00%",
            "expired, oldest 26 days",
            "TR-85000A",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 85000"), 1)
        self.assertNotIn("mona  85000", body)
        status, _h, text = self.c.request("GET", f"/trainer-board.csv{QUERY}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 85000"), 1)
        mona = next(r for r in rows[1:] if r[2] == "Mona 85000")
        self.assertEqual(mona[3:11], ["2", "1", "0", "0", "1", "50.00%", "1", "1"])
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM training_records WHERE record_id='TR-85000A'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/training/{pk}/withdraw", {"reason": "entered twice85000"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        moved = self.board()
        for needle in (
            "trainers: 2",
            "live: 2",
            "expired: 0",
            "in-date share: 100.00%",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
