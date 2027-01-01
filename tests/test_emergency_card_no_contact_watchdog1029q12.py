"""Live emergency card with no live contact named on Today.

Hand calculation first (today pinned 2027-01-11):
- Alpha1029Q12 opened 2026-12-01, card EC1029Q12 verified
  2027-01-10, interval 30 days, next review 2027-02-09 (in date),
  no contacts: Today names EC1029Q12 with "no live contact";
  Alpha is not in "Sites with no emergency card".
- Add Amal1029Q12: live contacts 1, line clears. Withdraw her:
  live contacts 0, line names EC1029Q12 again. Restore: clears.
- Beta1029Q12 card ECB1029Q12 with live contact Omar1029Q12:
  never named. Gamma1029Q12 closed 2027-01-05, card ECG1029Q12
  with no contacts: not named. Delta1029Q12 with no card: named
  only under "Sites with no emergency card".
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EmergencyCardNoContact1029Q12Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in (
            "Alpha1029Q12",
            "Beta1029Q12",
            "Gamma1029Q12",
            "Delta1029Q12",
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 Gate Way",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        return str(body)

    def card(self, card_id: str, site_id: str, verified: str) -> int:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": card_id,
                "site_id": site_id,
                "assembly_point": "Gate1029Q12",
                "reporting_means": "radio then phone",
                "verified_date": verified,
                "verified_by": "Nadia1029Q12",
                "review_interval_days": "30",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM emergency_cards WHERE card_id=?", (card_id,))[0][0]
        )

    def contact(self, card_pk: int, contact_id: str, person: str) -> int:
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "add_contact",
                "contact_id": contact_id,
                "person_name": person,
                "role": "site manager",
                "phone": "0100-1029",
                "duty_note": "accounts for all at Gate1029Q12",
            },
        )
        return int(
            self.sql(
                "SELECT id FROM emergency_contacts WHERE contact_id=?", (contact_id,)
            )[0][0]
        )

    def test_card_with_no_live_contact_named_until_contact_stands(self) -> None:
        alpha_card = self.card("EC1029Q12", "1", "2027-01-10")
        beta_card = self.card("ECB1029Q12", "2", "2027-01-10")
        self.contact(beta_card, "CTB1029Q12", "Omar1029Q12")
        self.card("ECG1029Q12", "3", "2027-01-04")
        self.post_ok(
            "/sites/3/close",
            {"closed_date": "2027-01-05", "closure_reason": "done1029q12"},
        )

        body = self.today()
        self.assertIn("Emergency cards with no live contact", body)
        self.assertIn("EC1029Q12", body)
        self.assertIn("Alpha1029Q12", body)
        self.assertIn("no live contact", body)
        # Beta has a live contact, Gamma is closed: neither card named.
        self.assertNotIn("ECB1029Q12", body)
        self.assertNotIn("ECG1029Q12", body)
        # Delta has no card at all: named under the no-card heading.
        self.assertIn("Sites with no emergency card", body)
        self.assertIn("Delta1029Q12", body)

        amal_pk = self.contact(alpha_card, "CT1029Q12", "Amal1029Q12")
        self.assertNotIn("EC1029Q12", self.today())

        self.post_ok(
            f"/emergency-card/{alpha_card}/contact/{amal_pk}",
            {
                "form": "withdraw",
                "reason": "left1029q12",
                "actor": "Nadia1029Q12",
                "event_date": "2027-01-11",
            },
        )
        body = self.today()
        self.assertIn("EC1029Q12", body)
        self.assertIn("no live contact", body)

        self.post_ok(
            f"/emergency-card/{alpha_card}/contact/{amal_pk}",
            {
                "form": "restore",
                "reason": "back1029q12",
                "actor": "Nadia1029Q12",
                "event_date": "2027-01-11",
            },
        )
        self.assertNotIn("EC1029Q12", self.today())
