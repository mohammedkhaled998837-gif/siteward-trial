"""Drill correction resubmitted with recorded values is refused.

Hand calculation first (today 2027-01-11):
- DR-3100 fire drill 2027-01-08, evacuation 240 seconds,
  expected 42, accounted 40 -> missing 2. Named muster:
  Sara3100 accounted, Omar3100 missing -> named 2,
  accounted 1, missing 1.
- Resubmitting the correction form with the recorded
  240 / 42 / 40 must be refused by name and write no
  correction note; counts stand.
- A real correction, accounted 40 -> 41 with a reason:
  missing 1, one correction note. Resubmitting 240 / 42 / 41
  is refused the same way and the note still stands once.
- Correcting Sara3100's muster status to the recorded
  "accounted" is refused by name with no history line;
  flipping her to missing works (named accounted 0,
  missing 2), and resubmitting "missing" is refused with
  the history still one line.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillSameCorrectionWd3100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Drill Site3100",
                "street_address": "4 Alarm Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-3100",
                "site_id": "1",
                "drill_date": "2027-01-08",
                "kind": "fire",
                "conducted_by": "Mona3100",
                "scenario": "Workshop fire3100",
                "assembly_point": "Gate B3100",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "cadence_days": "90",
                "notes": "January drill3100",
            },
        )
        self.pk = int(self.sql("SELECT id FROM emergency_drills")[0][0])
        for name, status in (("Sara3100", "accounted"), ("Omar3100", "missing")):
            self.post_ok(
                f"/drills/{self.pk}",
                {
                    "form": "muster",
                    "person_name": name,
                    "muster_point": "Gate B3100",
                    "status": status,
                    "counted_by": "Mona3100",
                    "counted_at": "09:05",
                },
            )
        self.sara = int(
            self.sql("SELECT id FROM drill_muster WHERE person_name='Sara3100'")[0][0]
        )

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

    def correct(self, accounted: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/drills/{self.pk}",
            {
                "form": "correct",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": accounted,
                "reason": "recount3100",
                "actor": "Mona3100",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def muster_correct(self, status_value: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/drills/{self.pk}",
            {
                "form": "muster_correct",
                "entry_id": str(self.sara),
                "status": status_value,
                "reason": "found3100",
                "actor": "Mona3100",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_same_correction_refused_counts_stand(self) -> None:
        status, body = self.correct("40")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already stands", body)
        self.assertIn("DR-3100", body)
        row = self.sql(
            "SELECT evacuation_seconds, expected_headcount,"
            " accounted_headcount, correction_note FROM emergency_drills"
        )[0]
        self.assertEqual(row, (240, 42, 40, ""))

        status, _body = self.correct("41")
        self.assertTrue(status.startswith("303"), status)
        row = self.sql(
            "SELECT accounted_headcount, correction_note FROM emergency_drills"
        )[0]
        self.assertEqual(row[0], 41)
        self.assertEqual(row[1].count("Corrected"), 1)

        status, body = self.correct("41")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already stands", body)
        row = self.sql(
            "SELECT accounted_headcount, correction_note FROM emergency_drills"
        )[0]
        self.assertEqual(row[0], 41)
        self.assertEqual(row[1].count("Corrected"), 1)

        status, body = self.muster_correct("accounted")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already stands", body)
        self.assertIn("Sara3100", body)
        row = self.sql(
            "SELECT status, history FROM drill_muster WHERE id=?", (self.sara,)
        )[0]
        self.assertEqual(row, ("accounted", ""))

        status, _body = self.muster_correct("missing")
        self.assertTrue(status.startswith("303"), status)
        counts = self.sql(
            "SELECT status, COUNT(*) FROM drill_muster"
            " WHERE withdrawn=0 GROUP BY status ORDER BY status"
        )
        self.assertEqual(counts, [("missing", 2)])
        row = self.sql(
            "SELECT status, history FROM drill_muster WHERE id=?", (self.sara,)
        )[0]
        self.assertEqual(row[0], "missing")
        self.assertEqual(row[1].count("Corrected"), 1)

        status, body = self.muster_correct("missing")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already stands", body)
        row = self.sql(
            "SELECT status, history FROM drill_muster WHERE id=?", (self.sara,)
        )[0]
        self.assertEqual(row[0], "missing")
        self.assertEqual(row[1].count("Corrected"), 1)


if __name__ == "__main__":
    unittest.main()
