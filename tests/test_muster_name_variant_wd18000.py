"""One muster person, one entry, however the name is written.

Hand calculation first (today 2027-01-11): drill DR-18000 on
2027-01-08, expected 5, accounted 4, missing 1, cadence 90.
Named muster "Sara 18000" accounted at Gate A: live named 1,
accounted 1, missing 0. Re-submitting her as "sara  18000" at
Gate B as missing is refused naming the standing entry, live
stays 1/1/0. "Omar 18000" missing at Gate B stands: live 2,
accounted 1, missing 1. Withdrawing Sara leaves live 1; recording
"SARA 18000" again is accepted (withdrawn does not block), live
2/1/1. Restoring the original withdrawn Sara entry is then
refused, live stays 2/1/1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class MusterNameVariantWd18000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Muster Site18000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-18000",
                "site_id": "1",
                "drill_date": "2027-01-08",
                "kind": "fire",
                "conducted_by": "Mona18000",
                "scenario": "Workshop fire18000",
                "assembly_point": "Gate A",
                "evacuation_seconds": "180",
                "expected_headcount": "5",
                "accounted_headcount": "4",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM emergency_drills")[0][0])
        self.add("Sara 18000", "Gate A", "accounted")
        self.sara = int(self.sql("SELECT id FROM drill_muster")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def add(self, person: str, point: str, status: str) -> str:
        return self.post_ok(
            f"/drills/{self.pk}",
            {
                "form": "muster",
                "person_name": person,
                "muster_point": point,
                "status": status,
                "counted_by": "Warden18000",
                "counted_at": "09:42",
            },
        )

    def live(self) -> tuple[int, int, int]:
        rows = self.sql(
            "SELECT COUNT(*), SUM(status='accounted'), SUM(status='missing') "
            "FROM drill_muster WHERE withdrawn=0"
        )
        return (
            int(rows[0][0]),
            int(rows[0][1] or 0),
            int(rows[0][2] or 0),
        )

    def transition(self, form: str, reason: str) -> str:
        return self.post_ok(
            f"/drills/{self.pk}",
            {
                "form": form,
                "entry_id": str(self.sara),
                "reason": reason,
                "actor": "Dana18000",
                "event_date": "2027-01-11",
            },
        )

    def test_name_variant_not_counted_twice(self) -> None:
        self.assertEqual(self.live(), (1, 1, 0))
        body = self.add("sara  18000", "Gate B", "missing")
        self.assertIn("Sara 18000", body)
        self.assertIn("Gate A", body)
        self.assertEqual(self.live(), (1, 1, 0))

        self.add("Omar 18000", "Gate B", "missing")
        self.assertEqual(self.live(), (2, 1, 1))

        self.transition("muster_withdraw", "entered twice18000")
        self.assertEqual(self.live(), (1, 0, 1))
        self.add("SARA 18000", "Gate A", "accounted")
        self.assertEqual(self.live(), (2, 1, 1))

        body = self.transition("muster_restore", "roster confirmed18000")
        self.assertIn("already counted", body)
        self.assertEqual(self.live(), (2, 1, 1))


if __name__ == "__main__":
    unittest.main()
