"""Emergency card correction resubmitted unchanged: refused.

Hand calculation first (today 2027-01-11): card EC-2800
verified 2027-01-04, interval 7 days -> next review due
2027-01-11, due today, overdue 0. Assembly point written
"Gate B2800 nrth", corrected to "Gate B2800 north" with a
reason; due date stands, live contacts 1. Resubmitting that
same card form, and Sara2800's contact form with her recorded
values, must each be refused by name and write no "no change"
history line. A real interval change 7 -> 14 afterwards moves
the due date to 2027-01-18.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EmergencySameCorrectionWd2800Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Card Site2800",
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

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_identical_corrections_refused_history_stands(self) -> None:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": "EC-2800",
                "site_id": "1",
                "assembly_point": "Gate B2800 nrth",
                "reporting_means": "radio channel 2800 then phone",
                "verified_date": "2027-01-04",
                "verified_by": "Nadia2800",
                "review_interval_days": "7",
                "notes": "",
            },
        )
        card_pk = self.sql("SELECT id FROM emergency_cards")[0][0]
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "add_contact",
                "contact_id": "CT-2800-S",
                "person_name": "Sara2800",
                "role": "fire warden",
                "phone": "0103-2800",
                "duty_note": "sweeps level 2",
            },
        )
        body = self.get_ok("/emergency-card")
        self.assertIn("live contacts: 1", body)
        self.assertIn("2027-01-11", body)

        correct = {
            "form": "correct",
            "assembly_point": "Gate B2800 north",
            "reporting_means": "radio channel 2800 then phone",
            "verified_date": "2027-01-04",
            "verified_by": "Nadia2800",
            "review_interval_days": "7",
            "reason": "Sign spelling2800",
            "actor": "Nadia2800",
            "event_date": "2027-01-11",
        }
        self.post_ok(f"/emergency-card/{card_pk}", correct)
        note_before = self.sql("SELECT correction_note FROM emergency_cards")[0][0]
        self.assertIn("Gate B2800 nrth -> Gate B2800 north", note_before)

        self.post_refused(f"/emergency-card/{card_pk}", correct, "already stands")
        self.assertEqual(
            self.sql("SELECT correction_note FROM emergency_cards"),
            [(note_before,)],
        )

        contact_pk = self.sql("SELECT id FROM emergency_contacts")[0][0]
        self.post_refused(
            f"/emergency-card/{card_pk}/contact/{contact_pk}",
            {
                "form": "correct",
                "person_name": "Sara2800",
                "role": "fire warden",
                "phone": "0103-2800",
                "duty_note": "sweeps level 2",
                "reason": "checked against sheet2800",
                "actor": "Nadia2800",
                "event_date": "2027-01-11",
            },
            "already stands",
        )
        self.assertEqual(
            self.sql("SELECT correction_note FROM emergency_contacts"), [("",)]
        )
        detail = self.get_ok(f"/emergency-card/{card_pk}")
        self.assertNotIn("no change", detail)
        self.assertIn("2027-01-11", detail)

        # A real interval change still goes through: due
        # 2027-01-04 + 14 days = 2027-01-18.
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {**correct, "review_interval_days": "14", "reason": "interval2800"},
        )
        detail = self.get_ok(f"/emergency-card/{card_pk}")
        self.assertIn("2027-01-18", detail)


if __name__ == "__main__":
    unittest.main()
