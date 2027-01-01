"""A withdrawn emergency contact is not restored onto a withdrawn card.

Hand calculation first (today 2027-01-11):
- Card EC-11535 verified 2027-01-04, interval 7 days -> due
  2027-01-11. Contacts Amal11535 and Omar11535: live contacts 2.
- Withdraw Omar11535: live contacts 1.
- Withdraw the card: live cards 0.
- Restoring Omar11535 while the card is withdrawn is refused
  naming EC-11535; Omar11535 stays withdrawn.
- Restore the card: live cards 1, live contacts 1 (Amal11535 only).
- Restore Omar11535 on the live card: live contacts 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EmergencyContactRestoreWithdrawnCardMain1153s5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Card Site11535",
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

    def act(self, path: str, form: str, reason: str) -> str:
        return self.post_ok(
            path,
            {
                "form": form,
                "reason": reason,
                "actor": "Mona11535",
                "event_date": "2027-01-11",
            },
        )

    def test_contact_restore_refused_on_withdrawn_card(self) -> None:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": "EC-11535",
                "site_id": "1",
                "assembly_point": "Gate A11535",
                "reporting_means": "radio then phone",
                "verified_date": "2027-01-04",
                "verified_by": "Nadia11535",
                "review_interval_days": "7",
                "notes": "",
            },
        )
        card_pk = self.sql("SELECT id FROM emergency_cards")[0][0]
        for contact_id, name, role, phone in (
            ("CT-11535-A", "Amal11535", "site manager", "0100-11535"),
            ("CT-11535-O", "Omar11535", "first aider", "0101-11535"),
        ):
            self.post_ok(
                f"/emergency-card/{card_pk}",
                {
                    "form": "add_contact",
                    "contact_id": contact_id,
                    "person_name": name,
                    "role": role,
                    "phone": phone,
                    "duty_note": "accounts for all",
                },
            )
        self.assertIn("live contacts: 2", self.get_ok("/emergency-card"))

        omar_pk = self.sql(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-11535-O'"
        )[0][0]
        contact_path = f"/emergency-card/{card_pk}/contact/{omar_pk}"
        card_path = f"/emergency-card/{card_pk}"
        self.act(contact_path, "withdraw", "entered twice11535")
        self.assertIn("live contacts: 1", self.get_ok("/emergency-card"))
        self.act(card_path, "withdraw", "site paused11535")
        self.assertIn("Live cards: 0", self.get_ok("/emergency-card"))

        body = self.act(contact_path, "restore", "gate log confirmed11535")
        self.assertIn("EC-11535", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM emergency_contacts WHERE contact_id='CT-11535-O'"
            ),
            [(1,)],
        )

        self.act(card_path, "restore", "site resumed11535")
        body = self.get_ok("/emergency-card")
        self.assertIn("Live cards: 1", body)
        self.assertIn("live contacts: 1", body)

        self.act(contact_path, "restore", "gate log confirmed11535")
        self.assertIn("live contacts: 2", self.get_ok("/emergency-card"))
