"""Training-matrix correction with recorded values refused.

Hand expectation, written before running (wd4700). Today
2027-01-11. Worker W4700 trained "Fall protection4700" on
2026-06-01. Requirement TR-4700 first recorded misspelled
"Fall protction4700", interval 365 days entered, basis
"Plan4700 rev A": no record matches the misspelling, so the
one cell is missing, coverage 0.00%. Submitting the
correction form with every recorded value (interval written
0365, the recorded 365) must be refused by name, write no
history and leave the cell missing. A real spelling
correction to "Fall protection4700" with a written reason
matches the record: expiry 2026-06-01 + 365 days =
2027-06-01, current, coverage 100.00%, one history line
naming old -> new. Resubmitting that same form is refused
and the history stays one line.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

RECORDED = {
    "topic": "Fall protction4700",
    "interval_days": "365",
    "basis": "Plan4700 rev A",
}


class TrainingMatrixSameCorrectionWd4700Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name) VALUES (?,?)",
            ("W4700", "Sara4700"),
        )
        conn.execute(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES (?,?,?,?,?)",
            ("T4700", "W4700", "Fall protection4700", "2026-06-01", "owner_review"),
        )
        conn.commit()
        conn.close()
        self.post_ok(
            "/training-matrix",
            {
                "requirement_id": "TR-4700",
                **RECORDED,
                "decided_by": "Manager4700",
            },
        )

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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def pk(self) -> int:
        return int(self.sql("SELECT id FROM training_requirements")[0][0])

    def note(self) -> str:
        return str(self.sql("SELECT correction_note FROM training_requirements")[0][0])

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {**RECORDED, "reason": "spelling4700"}
        fields.update(over)
        status, _h, body = self.c.post(f"/training-matrix/{self.pk()}/correct", fields)
        return str(status), str(body)

    def test_identical_correction_refused_history_stands(self) -> None:
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("missing: 1", body)
        self.assertIn("coverage: 0.00%", body)
        self.assertEqual(self.note(), "")

        # Identical correction (0365 is the recorded 365):
        # refused by name, no history, cell still missing.
        status, body = self.correct(interval_days="0365")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("TR-4700", body)
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.note(), "")

        # Blank reason on a real change: refused, nothing stored.
        status, body = self.correct(topic="Fall protection4700", reason="")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("reason is empty", body)
        self.assertEqual(self.note(), "")
        self.assertEqual(
            self.sql("SELECT topic FROM training_requirements"),
            [("Fall protction4700",)],
        )

        # Real spelling correction: current, one history line.
        status, body = self.correct(topic="Fall protection4700")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Fall protction4700", self.note())
        self.assertIn("Fall protection4700", self.note())
        self.assertEqual(self.note().count("->"), 1)
        body = self.get_ok("/training-matrix")
        self.assertIn("current: 1", body)
        self.assertIn("coverage: 100.00%", body)
        self.assertIn("2027-06-01", body)

        # Resubmitting the same form: refused, history stays one.
        status, body = self.correct(topic="Fall protection4700")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.note().count("->"), 1)
        body = self.get_ok("/training-matrix")
        self.assertIn("current: 1", body)
        self.assertIn("coverage: 100.00%", body)
