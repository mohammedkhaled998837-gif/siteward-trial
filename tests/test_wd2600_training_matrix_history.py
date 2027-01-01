"""Training matrix correction history keeps every correction.

Hand calculation first (today 2027-01-11):
- Worker W2600 trained "Fall protection2600" on 2026-06-01.
- Requirement topic is first recorded misspelled
  "Fall protction2600", manager interval 365 days, basis
  "Plan2600 rev A": no record matches the misspelling, so the
  one cell is missing, coverage 0.00%.
- Correcting the spelling to "Fall protection2600" with a
  reason matches the record: expiry 2026-06-01 + 365 days =
  2027-06-01, current, coverage 100.00%.
- A second correction, interval 365 -> 180 days and basis
  "Plan2600 rev A" -> "Plan2600 rev B" with its own reason:
  expiry 2026-06-01 + 180 days = 2026-11-28, expired,
  coverage 0.00%.
- Both corrections stay named old -> new with their reasons
  on the matrix screen and in the CSV correction_note
  column; the second correction must not erase the first.
- A correction without a reason is refused and stores
  nothing.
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


class TrainingMatrixHistoryWd2600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name) VALUES (?,?)",
            ("W2600", "Sara2600"),
        )
        conn.execute(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES (?,?,?,?,?)",
            ("T2600", "W2600", "Fall protection2600", "2026-06-01", "owner_review"),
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_second_correction_keeps_first_screen_and_csv(self) -> None:
        self.post_ok(
            "/training-matrix",
            {
                "requirement_id": "TR-2600",
                "topic": "Fall protction2600",
                "interval_days": "365",
                "basis": "Plan2600 rev A",
                "decided_by": "Manager2600",
            },
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("missing: 1", body)
        self.assertIn("coverage: 0.00%", body)

        pk = self.sql("SELECT id FROM training_requirements")[0][0]
        self.post_ok(
            f"/training-matrix/{pk}/correct",
            {
                "topic": "Fall protection2600",
                "interval_days": "365",
                "basis": "Plan2600 rev A",
                "reason": "spelling2600",
            },
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("current: 1", body)
        self.assertIn("coverage: 100.00%", body)
        self.assertIn("2027-06-01", body)

        self.post_ok(
            f"/training-matrix/{pk}/correct",
            {
                "topic": "Fall protection2600",
                "interval_days": "180",
                "basis": "Plan2600 rev B",
                "reason": "plan shortened2600",
            },
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("expired: 1", body)
        self.assertIn("coverage: 0.00%", body)
        self.assertIn("2026-11-28", body)
        # First correction still named after the second.
        self.assertIn("Fall protction2600", body)
        self.assertIn("spelling2600", body)
        self.assertIn("plan shortened2600", body)
        self.assertIn("Plan2600 rev A", body)
        self.assertIn("Plan2600 rev B", body)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/training-matrix.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "expired")
        self.assertEqual(rows[0]["expiry"], "2026-11-28")
        note = rows[0]["correction_note"]
        self.assertIn("Fall protction2600", note)
        self.assertIn("spelling2600", note)
        self.assertIn("plan shortened2600", note)

        status, _h, _b = self.c.post(
            f"/training-matrix/{pk}/correct",
            {
                "topic": "Fall protection2600",
                "interval_days": "90",
                "basis": "Plan2600 rev C",
                "reason": "",
            },
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertEqual(
            self.sql("SELECT interval_days, basis FROM training_requirements"),
            [(180, "Plan2600 rev B")],
        )


if __name__ == "__main__":
    unittest.main()
