"""main2140-site-4: mistyped emergency card notes correctable.

Hand calculation first (today 2027-01-11, site opened 2026-12-01):
card EC-2140S4 verified 2027-01-04, interval 7 days -> next review
due 2027-01-11, due today, overdue 0, one live contact. Notes typed
"muster at Gate B2140S4 nrth shed" corrected alone to the north
shed wording with a reason; due date and live contacts 1 stand,
old -> new named. Clearing the notes stands; resubmitting recorded
values and a notes change with no reason are refused, nothing
stored. An absent notes field keeps the recorded notes.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EmergencyCardNotesMain2140S4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Card Site2140S4",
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

    def test_mistyped_notes_corrected_due_and_contacts_stand(self) -> None:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": "EC-2140S4",
                "site_id": "1",
                "assembly_point": "Gate B2140S4",
                "reporting_means": "radio channel 2140 then phone",
                "verified_date": "2027-01-04",
                "verified_by": "Nadia2140S4",
                "review_interval_days": "7",
                "notes": "muster at Gate B2140S4 nrth shed",
            },
        )
        card_pk = self.sql("SELECT id FROM emergency_cards")[0][0]
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "add_contact",
                "contact_id": "CT-2140S4-S",
                "person_name": "Sara2140S4",
                "role": "fire warden",
                "phone": "0103-2140",
                "duty_note": "sweeps level 2",
            },
        )
        body = self.get_ok("/emergency-card")
        self.assertIn("live contacts: 1", body)
        self.assertIn("2027-01-11", body)

        correct = {
            "form": "correct",
            "assembly_point": "Gate B2140S4",
            "reporting_means": "radio channel 2140 then phone",
            "verified_date": "2027-01-04",
            "verified_by": "Nadia2140S4",
            "review_interval_days": "7",
            "notes": "muster at Gate B2140S4 north shed",
            "reason": "Sign spelling2140S4",
            "actor": "Nadia2140S4",
            "event_date": "2027-01-11",
        }
        self.post_ok(f"/emergency-card/{card_pk}", correct)
        self.assertEqual(
            self.sql("SELECT notes FROM emergency_cards"),
            [("muster at Gate B2140S4 north shed",)],
        )
        body = self.get_ok(f"/emergency-card/{card_pk}")
        self.assertIn("muster at Gate B2140S4 north shed", body)
        self.assertIn("nrth shed -&gt; muster at Gate B2140S4 north shed", body)
        self.assertIn("2027-01-11", body)

        # Resubmitting recorded values, notes included, is refused.
        self.post_refused(f"/emergency-card/{card_pk}", correct, "already stands")
        # A notes change with no reason is refused, nothing stored.
        self.post_refused(
            f"/emergency-card/{card_pk}",
            {**correct, "notes": "other2140S4", "reason": ""},
            "reason",
        )
        self.assertEqual(
            self.sql("SELECT notes FROM emergency_cards"),
            [("muster at Gate B2140S4 north shed",)],
        )

        # Clearing the notes with a reason stands, old wording named.
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {**correct, "notes": "", "reason": "Note was for another gate2140S4"},
        )
        self.assertEqual(self.sql("SELECT notes FROM emergency_cards"), [("",)])

        # Absent notes field keeps recorded notes: restore wording,
        # then change interval alone without a notes field.
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {**correct, "reason": "Note restored2140S4"},
        )
        absent = {k: v for k, v in correct.items() if k != "notes"}
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {**absent, "review_interval_days": "14", "reason": "Interval2140S4"},
        )
        self.assertEqual(
            self.sql("SELECT notes, review_interval_days FROM emergency_cards"),
            [("muster at Gate B2140S4 north shed", 14)],
        )
        body = self.get_ok("/emergency-card")
        self.assertIn("2027-01-18", body)
        self.assertIn("live contacts: 1", body)
