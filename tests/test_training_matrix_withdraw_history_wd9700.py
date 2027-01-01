"""Training matrix requirement withdraw/restore history (wd9700).

Hand calculation first (today 2027-01-11):
- W9700 trained "Fall9700" 2026-06-01; requirement TR-9700 with a
  manager interval of 365 days -> expiry 2027-06-01, cells 1,
  current 1, expired 0, missing 0, coverage 100.00%.
- Withdraw (entered twice9700): cells 0, coverage undefined.
- Restore (plan confirmed9700): cells 1, current 1, coverage
  100.00% once, and screen + CSV name both events.
- Withdraw again (wrong topic9700): cells 0, all three events
  stay named on screen.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class TrainingMatrixWithdrawHistoryWd9700Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name) VALUES ('W9700','Ann9700')"
        )
        conn.execute(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES"
            " ('T9700','W9700','Fall9700','2026-06-01','owner_review')"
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

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_withdraw_restore_history_stands(self) -> None:
        self.post_ok(
            "/training-matrix",
            {
                "requirement_id": "TR-9700",
                "topic": "Fall9700",
                "interval_days": "365",
                "basis": "Plan9700",
                "decided_by": "Manager9700",
            },
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("expired: 0", body)
        self.assertIn("missing: 0", body)
        self.assertIn("coverage: 100.00%", body)
        self.assertIn("2027-06-01", body)
        pk = self.sql(
            "SELECT id FROM training_requirements WHERE requirement_id='TR-9700'"
        )[0][0]

        self.post_ok(f"/training-matrix/{pk}/withdraw", {"reason": "entered twice9700"})
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 0", body)
        self.assertIn("coverage: undefined", body)
        self.assertIn("entered twice9700", body)

        self.post_ok(f"/training-matrix/{pk}/restore", {"reason": "plan confirmed9700"})
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("coverage: 100.00%", body)
        self.assertIn("entered twice9700", body)
        self.assertIn("plan confirmed9700", body)
        csv_body = self.get_ok("/training-matrix.csv")
        self.assertIn("entered twice9700", csv_body)
        self.assertIn("plan confirmed9700", csv_body)

        self.post_ok(f"/training-matrix/{pk}/withdraw", {"reason": "wrong topic9700"})
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 0", body)
        self.assertIn("entered twice9700", body)
        self.assertIn("plan confirmed9700", body)
        self.assertIn("wrong topic9700", body)


if __name__ == "__main__":
    unittest.main()
