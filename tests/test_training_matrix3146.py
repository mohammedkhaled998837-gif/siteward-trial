"""Training matrix: manager-entered refresher interval per required
topic, worker x topic cells from existing training records.

Hand calculation first (today 2027-01-11):
- Fall protection, manager interval 365 days: W1 trained
  2026-06-01 -> expiry 2027-06-01 current; W2 trained 2025-12-01
  -> expiry 2026-12-01 expired.
- First aid, manager interval 730 days: W1 trained 2026-01-20 ->
  expiry 2028-01-20 current; W2 no record -> missing.
Cells 4 = current 2, expired 1, missing 1, coverage 50.00%.
- Correct fall interval 365 -> 180 with reason: W1 expiry becomes
  2026-11-28 expired, so current 1, expired 2, missing 1, 25.00%,
  old -> new visible.
- Withdraw first aid with reason: cells 2, current 0, expired 2,
  missing 0. Restore: cells 4 again.
- Duplicate live topic in different case, duplicate id, blank
  interval and interval 0 are refused by name, nothing saved.
- CSV: header + 4 cell rows, formula basis escaped.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class TrainingMatrix3146Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id, full_name) VALUES (?,?)",
            [("W1", "Ann3146"), ("W2", "Bob3146")],
        )
        conn.executemany(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES (?,?,?,?,?)",
            [
                ("T1", "W1", "Fall protection", "2026-06-01", "owner_review"),
                ("T2", "W2", "fall protection", "2025-12-01", "owner_review"),
                ("T3", "W1", "First aid", "2026-01-20", "owner_review"),
            ],
        )
        conn.commit()
        conn.close()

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

    def create(self, **over: str) -> None:
        fields = {
            "requirement_id": "TR-FALL",
            "topic": "Fall protection",
            "interval_days": "365",
            "basis": "Site training plan3146",
            "decided_by": "Manager3146",
        }
        fields.update(over)
        self.post_ok("/training-matrix", fields)

    def test_matrix_counts_correct_withdraw_restore(self) -> None:
        self.create()
        self.create(
            requirement_id="TR-FIRST",
            topic="First aid",
            interval_days="730",
            basis="=plan3146",
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 4", body)
        self.assertIn("current: 2", body)
        self.assertIn("expired: 1", body)
        self.assertIn("missing: 1", body)
        self.assertIn("coverage: 50.00%", body)
        self.assertIn("2027-06-01", body)
        self.assertIn("2028-01-20", body)

        fall_pk = self.sql(
            "SELECT id FROM training_requirements WHERE requirement_id='TR-FALL'"
        )[0][0]
        self.post_ok(
            f"/training-matrix/{fall_pk}/correct",
            {
                "topic": "Fall protection",
                "interval_days": "180",
                "basis": "Site training plan3146",
                "reason": "plan shortened3146",
            },
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("current: 1", body)
        self.assertIn("expired: 2", body)
        self.assertIn("coverage: 25.00%", body)
        self.assertIn("365", body)
        self.assertIn("180", body)

        first_pk = self.sql(
            "SELECT id FROM training_requirements WHERE requirement_id='TR-FIRST'"
        )[0][0]
        self.post_ok(f"/training-matrix/{first_pk}/withdraw", {"reason": "paused3146"})
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 2", body)
        self.assertIn("current: 0", body)
        self.assertIn("missing: 0", body)
        self.post_ok(f"/training-matrix/{first_pk}/restore", {"reason": "resumed3146"})
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 4", body)

        csv_body = self.get_ok("/training-matrix.csv")
        lines = [ln for ln in csv_body.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 5)
        self.assertIn("'=plan3146", csv_body)

    def test_refusals_save_nothing(self) -> None:
        self.create()
        for over in (
            {"requirement_id": "TR-X", "topic": "FALL PROTECTION"},
            {"topic": "Other topic3146"},
            {"requirement_id": "TR-Y", "topic": "Ladders", "interval_days": ""},
            {"requirement_id": "TR-Z", "topic": "Ladders", "interval_days": "0"},
            {"requirement_id": "TR-W", "topic": "Ladders", "basis": ""},
        ):
            fields = {
                "requirement_id": "TR-FALL",
                "topic": "Fall protection",
                "interval_days": "365",
                "basis": "Site training plan3146",
                "decided_by": "Manager3146",
            }
            fields.update(over)
            status, _h, _b = self.c.post("/training-matrix", fields)
            self.assertTrue(status.startswith("400"), (over, status))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_requirements"), [(1,)])


if __name__ == "__main__":
    unittest.main()
