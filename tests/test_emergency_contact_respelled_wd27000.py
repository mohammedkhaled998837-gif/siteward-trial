"""Respelled emergency contact is the same person in the same role.

Hand calculation first (today 2027-01-11):
- Card EC-27000 verified 2027-01-10, interval 30 days, due
  2027-02-09, overdue 0. Contacts Amal 27000 (site manager)
  and Omar27000 (first aider): live contacts 2.
- Add CT-27000-B "Amal  27000" / "Site  Manager": refused
  naming CT-27000-A, live stays 2.
- Correct Omar27000 to the respelled Amal / site manager:
  refused naming CT-27000-A, Omar stands, live stays 2.
- Withdraw Amal 27000, add the respelled name as CT-27000-C:
  accepted, live 2. Restore the original: refused naming
  CT-27000-C, live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EmergencyContactRespelledWd27000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Card Site27000",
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
        self.post_ok(
            "/emergency-card",
            {
                "card_id": "EC-27000",
                "site_id": "1",
                "assembly_point": "Gate A27000",
                "reporting_means": "radio channel 27000 then phone",
                "verified_date": "2027-01-10",
                "verified_by": "Nadia27000",
                "review_interval_days": "30",
                "notes": "",
            },
        )
        self.card_pk = self.sql("SELECT id FROM emergency_cards")[0][0]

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

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def contact(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "add_contact",
            "contact_id": "CT-27000-A",
            "person_name": "Amal 27000",
            "role": "site manager",
            "phone": "0100-27000",
            "duty_note": "accounts for all at Gate A27000",
        }
        fields.update(over)
        return fields

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM emergency_contacts WHERE withdrawn=0")[0][0]
        )

    def test_respelled_contact_refused_add_correct_restore(self) -> None:
        self.post_ok(f"/emergency-card/{self.card_pk}", self.contact())
        self.post_ok(
            f"/emergency-card/{self.card_pk}",
            self.contact(
                contact_id="CT-27000-O",
                person_name="Omar27000",
                role="first aider",
                phone="0101-27000",
            ),
        )
        self.assertEqual(self.live(), 2)
        body = self.c.request("GET", "/emergency-card")[2]
        self.assertIn("live contacts: 2", body)
        self.assertIn("2027-02-09", body)
        self.assertIn("overdue for review: 0", body)

        # Respelled same person + role under a new contact id.
        self.post_refused(
            f"/emergency-card/{self.card_pk}",
            self.contact(
                contact_id="CT-27000-B",
                person_name="Amal  27000",
                role="Site  Manager",
            ),
            "CT-27000-A",
        )
        self.assertEqual(self.live(), 2)

        # Correcting Omar into the respelled Amal is refused too.
        omar_pk = self.sql(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-27000-O'"
        )[0][0]
        self.post_refused(
            f"/emergency-card/{self.card_pk}/contact/{omar_pk}",
            {
                "form": "correct",
                "person_name": "Amal  27000",
                "role": "site manager",
                "phone": "0101-27000",
                "duty_note": "first aid",
                "reason": "Name fix27000",
                "actor": "Nadia27000",
                "event_date": "2027-01-11",
            },
            "CT-27000-A",
        )
        self.assertEqual(
            self.sql(
                "SELECT person_name FROM emergency_contacts "
                "WHERE contact_id='CT-27000-O'"
            ),
            [("Omar27000",)],
        )
        self.assertEqual(self.live(), 2)

        # Withdrawn Amal does not block the respelled re-add;
        # restoring the original then clashes with the standing one.
        amal_pk = self.sql(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-27000-A'"
        )[0][0]
        self.post_ok(
            f"/emergency-card/{self.card_pk}/contact/{amal_pk}",
            {
                "form": "withdraw",
                "reason": "On leave27000",
                "actor": "Nadia27000",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(), 1)
        self.post_ok(
            f"/emergency-card/{self.card_pk}",
            self.contact(contact_id="CT-27000-C", person_name="Amal  27000"),
        )
        self.assertEqual(self.live(), 2)
        self.post_refused(
            f"/emergency-card/{self.card_pk}/contact/{amal_pk}",
            {
                "form": "restore",
                "reason": "Back27000",
                "actor": "Nadia27000",
                "event_date": "2027-01-11",
            },
            "CT-27000-C",
        )
        self.assertEqual(self.live(), 2)
