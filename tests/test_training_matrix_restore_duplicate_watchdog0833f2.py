"""Restoring a withdrawn training requirement whose topic already
has a live replacement is refused, so one worker x topic cell is
never counted twice.

Hand calculation (today 2027-01-11):
- W0833F2 trained "Fall protection" 2026-06-01.
- TR-A0833F2 interval 365: expiry 2027-06-01, current, cells 1.
- Withdraw TR-A0833F2: cells 0.
- TR-B0833F2 topic "fall  protection" interval 180: expiry
  2026-11-28, expired, cells 1, expired 1, current 0.
- Restore TR-A0833F2 refused naming TR-B0833F2; TR-A0833F2 stays
  withdrawn, cells stay 1, expired 1, current 0.
- Control: withdraw TR-B0833F2, restore TR-A0833F2 stands:
  cells 1, current 1, expiry 2027-06-01.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class TrainingMatrixRestoreDuplicateWatchdog0833F2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name) VALUES (?,?)",
            ("W0833F2", "Mona0833F2"),
        )
        conn.execute(
            "INSERT INTO training_records(record_id, worker_id, topic,"
            " training_date, expiry_kind) VALUES (?,?,?,?,?)",
            ("T0833F2", "W0833F2", "Fall protection", "2026-06-01", "owner_review"),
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

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, body = self.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(str(status).startswith("200"), (path, status))
        return str(body)

    def create(self, requirement_id: str, topic: str, interval: str) -> int:
        self.post_ok(
            "/training-matrix",
            {
                "requirement_id": requirement_id,
                "topic": topic,
                "interval_days": interval,
                "basis": "Site training plan0833f2",
                "decided_by": "Manager0833F2",
            },
        )
        return int(
            self.sql(
                "SELECT id FROM training_requirements"
                f" WHERE requirement_id='{requirement_id}'"
            )[0][0]
        )

    def test_restore_beside_live_replacement_refused(self) -> None:
        a_pk = self.create("TR-A0833F2", "Fall protection", "365")
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("2027-06-01", body)

        self.post_ok(
            f"/training-matrix/{a_pk}/withdraw", {"reason": "plan replaced0833f2"}
        )
        self.assertIn("Cells: 0", self.get_ok("/training-matrix"))

        b_pk = self.create("TR-B0833F2", "fall  protection", "180")
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("expired: 1", body)
        self.assertIn("current: 0", body)
        self.assertIn("2026-11-28", body)

        status, body = self.post(
            f"/training-matrix/{a_pk}/restore", {"reason": "plan confirmed0833f2"}
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("TR-B0833F2", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM training_requirements"
                " WHERE requirement_id='TR-A0833F2'"
            ),
            [(1,)],
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("expired: 1", body)
        self.assertIn("current: 0", body)

        self.post_ok(
            f"/training-matrix/{b_pk}/withdraw", {"reason": "plan reverted0833f2"}
        )
        self.post_ok(
            f"/training-matrix/{a_pk}/restore", {"reason": "plan confirmed0833f2"}
        )
        body = self.get_ok("/training-matrix")
        self.assertIn("Cells: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("2027-06-01", body)


if __name__ == "__main__":
    unittest.main()
