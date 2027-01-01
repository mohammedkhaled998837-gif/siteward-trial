"""Emergency card CSV keeps correction history.

Hand calculation first (today 2027-01-11):
- Card EC-2516 verified 2027-01-04, interval 7 days ->
  next review due 2027-01-11, due today, overdue 0.
- Assembly point written "Gate B2516 nrth", corrected to
  "Gate B2516 north" with a reason; due date stands.
- Contact Sara2516 phone written 0102-2516, corrected to
  0103-2516 with a reason; live contacts 1 stands.
- CSV recipient must see both old -> new corrections and
  reasons, not the corrected values as if first recorded.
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


class EmergencyCsvHistoryWd2516Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Card Site2516",
                "street_address": "1 Card Way",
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

    def test_csv_names_card_and_contact_corrections(self) -> None:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": "EC-2516",
                "site_id": "1",
                "assembly_point": "Gate B2516 nrth",
                "reporting_means": "radio channel 2516 then phone",
                "verified_date": "2027-01-04",
                "verified_by": "Nadia2516",
                "review_interval_days": "7",
                "notes": "",
            },
        )
        card_pk = self.sql("SELECT id FROM emergency_cards")[0][0]
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "add_contact",
                "contact_id": "CT-2516-S",
                "person_name": "Sara2516",
                "role": "fire warden",
                "phone": "0102-2516",
                "duty_note": "sweeps level 2",
            },
        )
        body = self.get_ok("/emergency-card")
        self.assertIn("live contacts: 1", body)
        self.assertIn("2027-01-11", body)

        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "correct",
                "assembly_point": "Gate B2516 north",
                "reporting_means": "radio channel 2516 then phone",
                "verified_date": "2027-01-04",
                "verified_by": "Nadia2516",
                "review_interval_days": "7",
                "reason": "Sign spelling2516",
                "actor": "Nadia2516",
                "event_date": "2027-01-11",
            },
        )
        contact_pk = self.sql("SELECT id FROM emergency_contacts")[0][0]
        self.post_ok(
            f"/emergency-card/{card_pk}/contact/{contact_pk}",
            {
                "form": "correct",
                "person_name": "Sara2516",
                "role": "fire warden",
                "phone": "0103-2516",
                "duty_note": "sweeps level 2",
                "reason": "New number2516",
                "actor": "Nadia2516",
                "event_date": "2027-01-11",
            },
        )

        detail = self.get_ok(f"/emergency-card/{card_pk}")
        self.assertIn("Gate B2516 nrth -&gt; Gate B2516 north", detail)
        self.assertIn("0102-2516 -&gt; 0103-2516", detail)

        status, _h, text = self.c.request("GET", "/emergency-card.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["assembly_point"], "Gate B2516 north")
        self.assertEqual(row["phone"], "0103-2516")
        self.assertEqual(row["next_review_due"], "2027-01-11")
        self.assertIn(
            "Gate B2516 nrth -> Gate B2516 north", row["card_correction_note"]
        )
        self.assertIn("Sign spelling2516", row["card_correction_note"])
        self.assertIn("0102-2516 -> 0103-2516", row["contact_correction_note"])
        self.assertIn("New number2516", row["contact_correction_note"])


if __name__ == "__main__":
    unittest.main()
