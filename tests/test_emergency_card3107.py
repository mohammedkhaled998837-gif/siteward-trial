"""Site emergency contacts / assembly point card.

Hand calculation first (today 2027-01-11):
- Card EC-3107: assembly Gate A3107, verified 2026-12-01,
  review interval 30 days -> next review due 2026-12-31,
  overdue on 2027-01-11 by 11 days.
- Contacts Amal3107 (site manager), Omar3107 (first aider),
  Sara3107 (fire warden) -> live contacts 3.
- Second live card for the site, same contact ID twice, and the
  same person+role live again are refused by name.
- Withdraw Omar -> live contacts 2; restore -> 3.
- Re-verify 2027-01-10 -> next due 2027-02-09, overdue 0.
- Export header + 3 contact rows.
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


class EmergencyCard3107Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Card Site3107",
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

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def card(self, **over: str) -> dict[str, str]:
        fields = {
            "card_id": "EC-3107",
            "site_id": "1",
            "assembly_point": "Gate A3107",
            "reporting_means": "radio channel 3107 then phone",
            "verified_date": "2026-12-01",
            "verified_by": "Nadia3107",
            "review_interval_days": "30",
            "notes": "",
        }
        fields.update(over)
        return fields

    def contact(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "add_contact",
            "contact_id": "CT-3107-A",
            "person_name": "Amal3107",
            "role": "site manager",
            "phone": "0100-3107",
            "duty_note": "accounts for all at Gate A3107",
        }
        fields.update(over)
        return fields

    def test_card_contacts_review_and_export(self) -> None:
        # Blank assembly point is refused by name, nothing saved.
        self.post_refused(
            "/emergency-card", self.card(assembly_point=""), "assembly_point"
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM emergency_cards"), [(0,)])

        self.post_ok("/emergency-card", self.card())
        card_pk = self.sql("SELECT id FROM emergency_cards")[0][0]

        # One live card per site; same card ID twice refused.
        self.post_refused("/emergency-card", self.card(card_id="EC-3107-B"), "EC-3107")
        self.post_refused(
            "/emergency-card", self.card(card_id="ec-3107"), "already recorded"
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM emergency_cards"), [(1,)])

        self.post_ok(f"/emergency-card/{card_pk}", self.contact())
        self.post_ok(
            f"/emergency-card/{card_pk}",
            self.contact(
                contact_id="CT-3107-O",
                person_name="Omar3107",
                role="first aider",
                phone="0101-3107",
                duty_note="=SUM(A1)",
            ),
        )
        self.post_ok(
            f"/emergency-card/{card_pk}",
            self.contact(
                contact_id="CT-3107-S",
                person_name="Sara3107",
                role="fire warden",
                phone="0102-3107",
                duty_note="sweeps level 2",
            ),
        )
        # Duplicates and blanks save nothing.
        self.post_refused(
            f"/emergency-card/{card_pk}",
            self.contact(contact_id="ct-3107-a", person_name="Other3107"),
            "already recorded",
        )
        self.post_refused(
            f"/emergency-card/{card_pk}",
            self.contact(
                contact_id="CT-3107-X",
                person_name="amal3107",
                role="Site Manager",
            ),
            "already on this card",
        )
        self.post_refused(
            f"/emergency-card/{card_pk}",
            self.contact(contact_id="CT-3107-Y", person_name="NoPhone3107", phone=""),
            "phone",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM emergency_contacts"), [(3,)])

        body = self.get_ok("/emergency-card")
        self.assertIn("Live cards: 1", body)
        self.assertIn("live contacts: 3", body)
        self.assertIn("overdue for review: 1", body)
        self.assertIn("sites without a live card: 0", body)
        self.assertIn("2026-12-31", body)
        self.assertIn("11 days overdue", body)

        detail = self.get_ok(f"/emergency-card/{card_pk}")
        self.assertIn("Gate A3107", detail)
        self.assertIn("radio channel 3107 then phone", detail)
        self.assertIn("Amal3107", detail)
        self.assertIn("0102-3107", detail)

        omar_pk = self.sql(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-3107-O'"
        )[0][0]
        self.post_ok(
            f"/emergency-card/{card_pk}/contact/{omar_pk}",
            {
                "form": "withdraw",
                "reason": "On leave3107",
                "actor": "Nadia3107",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("live contacts: 2", self.get_ok("/emergency-card"))
        self.post_ok(
            f"/emergency-card/{card_pk}/contact/{omar_pk}",
            {
                "form": "restore",
                "reason": "Back3107",
                "actor": "Nadia3107",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("live contacts: 3", self.get_ok("/emergency-card"))

        # Correct Sara's phone and re-verify the card, with reasons.
        sara_pk = self.sql(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-3107-S'"
        )[0][0]
        self.post_ok(
            f"/emergency-card/{card_pk}/contact/{sara_pk}",
            {
                "form": "correct",
                "person_name": "Sara3107",
                "role": "fire warden",
                "phone": "0103-3107",
                "duty_note": "sweeps level 2",
                "reason": "New number3107",
                "actor": "Nadia3107",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "correct",
                "assembly_point": "Gate A3107",
                "reporting_means": "radio channel 3107 then phone",
                "verified_date": "2027-01-10",
                "verified_by": "Nadia3107",
                "review_interval_days": "30",
                "reason": "Numbers checked3107",
                "actor": "Nadia3107",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/emergency-card")
        self.assertIn("overdue for review: 0", body)
        self.assertIn("2027-02-09", body)
        detail = self.get_ok(f"/emergency-card/{card_pk}")
        self.assertIn("0102-3107 -&gt; 0103-3107", detail)
        self.assertIn("2026-12-01 -&gt; 2027-01-10", detail)

        # Withdrawn card refuses new contacts until restored.
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "withdraw",
                "reason": "Site paused3107",
                "actor": "Nadia3107",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("sites without a live card: 1", self.get_ok("/emergency-card"))
        self.post_refused(
            f"/emergency-card/{card_pk}",
            self.contact(contact_id="CT-3107-Z", person_name="Late3107"),
            "withdrawn",
        )
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "restore",
                "reason": "Site resumed3107",
                "actor": "Nadia3107",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live cards: 1", self.get_ok("/emergency-card"))

        status, _h, body = self.c.request("GET", "/emergency-card.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)  # header + 3 contacts
        flat = [cell for row in rows for cell in row]
        self.assertIn("Gate A3107", flat)
        self.assertIn("2027-02-09", flat)
        self.assertIn("'=SUM(A1)", flat)
        self.assertIn("live", flat)


if __name__ == "__main__":
    unittest.main()
