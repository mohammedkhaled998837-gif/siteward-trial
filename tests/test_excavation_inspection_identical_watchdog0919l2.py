"""Excavation inspection corrected/restored into an identical one.

Hand calculation first (today 2027-01-11):
- EX-0919L2 opened 2027-01-09, depth 6.5 ft, shoring. Inspection
  2027-01-11 by Mona0919L2, safe_to_enter, precautions
  shores-checked0919L2, notes morning0919L2: standing 1.
- Same day/result/findings/precautions/notes by Omar0919L2:
  standing 2 (a different person is a different inspection).
- Correcting Omar0919L2 -> Mona0919L2 (or mona0919l2) is refused
  naming EX-0919L2 and already recorded; the person stays
  Omar0919L2, no correction note, standing stays 2.
- Control: Omar0919L2 -> Petra0919L2 stands; standing 2.
- Withdraw the Mona0919L2 inspection (standing 1), re-record the
  identical Mona0919L2 inspection (standing 2), then restoring the
  withdrawn one is refused; standing stays 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Watchdog0919L2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0919L2",
                "street_address": "9 Dock Rd",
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
            "/excavations",
            {
                "excavation_id": "EX-0919L2",
                "site_id": "1",
                "location": "North trench0919L2",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-09",
                "notes": "",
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

    def inspect(self, person: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": person,
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "shores-checked0919L2",
                "notes": "morning0919L2",
            },
        )
        return str(status), str(body)

    def standing(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM excavation_inspections "
                "WHERE excavation_pk=1 AND withdrawn=0"
            )[0][0]
        )

    def test_correct_and_restore_into_identical_refused(self) -> None:
        status, _body = self.inspect("Mona0919L2")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 1)
        status, _body = self.inspect("Omar0919L2")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 2)
        second = self.sql(
            "SELECT MAX(id) FROM excavation_inspections WHERE excavation_pk=1"
        )[0][0]

        for name in ("Mona0919L2", "mona0919l2"):
            status, _h, body = self.c.post(
                "/excavations/1",
                {
                    "form": "correct_inspection_competent",
                    "inspection_id": str(second),
                    "competent_person": name,
                    "reason": "wrong name0919L2",
                },
            )
            self.assertTrue(str(status).startswith("200"), (status, body[-400:]))
            self.assertIn("EX-0919L2", str(body))
            self.assertIn("already recorded", str(body))
            self.assertEqual(self.standing(), 2)
            row = self.sql(
                "SELECT competent_person, correction_note FROM "
                f"excavation_inspections WHERE id={second}"
            )[0]
            self.assertEqual(row, ("Omar0919L2", ""))

        status, _h, _body = self.c.post(
            "/excavations/1",
            {
                "form": "correct_inspection_competent",
                "inspection_id": str(second),
                "competent_person": "Petra0919L2",
                "reason": "wrong name0919L2",
            },
        )
        self.assertTrue(str(status).startswith("303"), status)
        self.assertEqual(self.standing(), 2)

        first = self.sql(
            "SELECT MIN(id) FROM excavation_inspections WHERE excavation_pk=1"
        )[0][0]
        self.post_ok(
            "/excavations/1",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(first),
                "reason": "entered twice0919L2",
                "actor": "Mona0919L2",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.standing(), 1)
        status, _body = self.inspect("Mona0919L2")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 2)

        status, _h, body = self.c.post(
            "/excavations/1",
            {
                "form": "restore_inspection",
                "inspection_id": str(first),
                "reason": "was right0919L2",
                "actor": "Mona0919L2",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(str(status).startswith("200"), (status, body[-400:]))
        self.assertIn("EX-0919L2", str(body))
        self.assertIn("already recorded", str(body))
        self.assertEqual(self.standing(), 2)
        withdrawn = self.sql(
            "SELECT COUNT(*) FROM excavation_inspections "
            "WHERE excavation_pk=1 AND withdrawn=1"
        )[0][0]
        self.assertEqual(withdrawn, 1)


if __name__ == "__main__":
    unittest.main()
