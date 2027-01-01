"""Training requirement withdraw/restore stays in history.

Hand calculation first (today 2027-01-11):
- W10200 trained "Fall protection10200" on 2026-06-01.
- Requirement TR-10200, interval 365 days, basis Plan10200:
  expiry 2026-06-01 + 365 days = 2027-06-01, cells 1,
  current 1, coverage 100.00%.
- Withdraw "entered twice10200": cells 0, withdrawn named.
- Restore "plan confirmed10200": cells 1, current 1,
  coverage 100.00% once, and screen + CSV correction_note
  still name both reasons.
- Withdraw again "wrong topic10200": withdrawn, all three
  events named on screen.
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


class TrainingRequirementWithdrawHistoryWd10200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name) VALUES (?,?)",
            ("W10200", "Sara10200"),
        )
        conn.execute(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES (?,?,?,?,?)",
            ("T10200", "W10200", "Fall protection10200", "2026-06-01", "owner_review"),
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

    def test_withdraw_restore_history_screen_and_csv(self) -> None:
        self.post_ok(
            "/training-matrix",
            {
                "requirement_id": "TR-10200",
                "topic": "Fall protection10200",
                "interval_days": "365",
                "basis": "Plan10200",
                "decided_by": "Manager10200",
            },
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("coverage: 100.00%", body)
        self.assertIn("2027-06-01", body)

        pk = self.sql("SELECT id FROM training_requirements")[0][0]
        self.post_ok(
            f"/training-matrix/{pk}/withdraw", {"reason": "entered twice10200"}
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 0", body)
        self.assertIn("withdrawn", body)
        self.assertIn("entered twice10200", body)

        self.post_ok(
            f"/training-matrix/{pk}/restore", {"reason": "plan confirmed10200"}
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("coverage: 100.00%", body)
        # Withdraw reason still named after restore.
        self.assertIn("entered twice10200", body)
        self.assertIn("plan confirmed10200", body)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/training-matrix.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "current")
        self.assertEqual(rows[0]["expiry"], "2027-06-01")
        self.assertIn("entered twice10200", rows[0]["correction_note"])
        self.assertIn("plan confirmed10200", rows[0]["correction_note"])

        self.post_ok(f"/training-matrix/{pk}/withdraw", {"reason": "wrong topic10200"})
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 0", body)
        self.assertIn("entered twice10200", body)
        self.assertIn("plan confirmed10200", body)
        self.assertIn("wrong topic10200", body)


if __name__ == "__main__":
    unittest.main()
