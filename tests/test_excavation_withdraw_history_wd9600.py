"""Excavation and inspection withdraw/restore stay named.

Hand calculation before running (today 2027-01-11): EX-9600
depth 6.5 ft, shoring, opened 2027-01-09, inspected 2027-01-11
by Dana9600 safe to enter: live 1, not inspected today 0.
Withdrawing that inspection (entered twice9600, Mona9600)
leaves not inspected today 1; restoring it (inspection
confirmed9600, Omar9600) brings it back to 0 once, and the
detail screen must still name both events. Withdrawing the
excavation (duplicate9600, Sara9600) leaves live 0; restoring
it (wrong trench9600, Layla9600) brings live back to 1 once,
with both events named on the detail screen and in the CSV
correction_note. Withdrawing again (backfilled9600, Nadia9600)
leaves live 0 with all three excavation events named.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationWithdrawHistoryWd9600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Trench Site9600",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def test_withdraw_and_restore_stay_named(self) -> None:
        self.post(
            "/excavations",
            {
                "excavation_id": "EX-9600",
                "site_id": "1",
                "location": "North trench9600",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores9600",
                "opened_date": "2027-01-09",
                "notes": "",
            },
        )
        self.post(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": "Dana9600",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        body = self.get("/excavations")
        self.assertIn("Live excavations: 1", body)
        self.assertIn("not inspected today: 0", body)
        conn = sqlite3.connect(self.db)
        insp_id = conn.execute("SELECT MAX(id) FROM excavation_inspections").fetchone()[
            0
        ]
        conn.close()

        self.post(
            "/excavations/1",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(insp_id),
                "reason": "entered twice9600",
                "actor": "Mona9600",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("not inspected today: 1", self.get("/excavations"))
        self.post(
            "/excavations/1",
            {
                "form": "restore_inspection",
                "inspection_id": str(insp_id),
                "reason": "inspection confirmed9600",
                "actor": "Omar9600",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("not inspected today: 0", self.get("/excavations"))
        detail = self.get("/excavations/1")
        self.assertIn("entered twice9600", detail)
        self.assertIn("Mona9600", detail)
        self.assertIn("inspection confirmed9600", detail)
        self.assertIn("Omar9600", detail)

        self.post(
            "/excavations/1",
            {
                "form": "withdraw",
                "reason": "duplicate9600",
                "actor": "Sara9600",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live excavations: 0", self.get("/excavations"))
        self.post(
            "/excavations/1",
            {
                "form": "restore",
                "reason": "wrong trench9600",
                "actor": "Layla9600",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live excavations: 1", self.get("/excavations"))
        detail = self.get("/excavations/1")
        for needle in ("duplicate9600", "Sara9600", "wrong trench9600", "Layla9600"):
            self.assertIn(needle, detail)
        rows = list(csv.DictReader(io.StringIO(self.get("/excavations.csv"))))
        note = next(r for r in rows if r["excavation_id"] == "EX-9600")[
            "correction_note"
        ]
        for needle in ("duplicate9600", "Sara9600", "wrong trench9600", "Layla9600"):
            self.assertIn(needle, note)

        self.post(
            "/excavations/1",
            {
                "form": "withdraw",
                "reason": "backfilled9600",
                "actor": "Nadia9600",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live excavations: 0", self.get("/excavations"))
        detail = self.get("/excavations/1")
        for needle in ("duplicate9600", "wrong trench9600", "backfilled9600"):
            self.assertIn(needle, detail)
