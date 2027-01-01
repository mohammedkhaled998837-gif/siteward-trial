"""Emergency card/contact withdraw and restore stay in history.

Hand calculation first (today 2027-01-11):
- Card EC-8500 verified 2027-01-04, interval 7 days -> next review
  due 2027-01-11. Contacts Amal8500 and Omar8500: live cards 1,
  live contacts 2.
- Withdraw Omar8500 (entered twice8500, Mona8500): live contacts 1.
- Restore Omar8500 (gate log confirmed8500, Layla8500): live
  contacts 2 once; detail and CSV name both events.
- Withdraw card (site paused8500, Mona8500): live cards 0, sites
  without a live card 1. Restore (site resumed8500, Layla8500):
  live cards 1, sites without 0; detail and CSV name both events.
- Withdraw card again (wrong site8500): live cards 0, three events.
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


class EmergencyWithdrawHistoryWd8500Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Card Site8500",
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

    def act(self, path: str, form: str, reason: str, actor: str) -> None:
        self.post_ok(
            path,
            {
                "form": form,
                "reason": reason,
                "actor": actor,
                "event_date": "2027-01-11",
            },
        )

    def test_withdraw_restore_history_stands(self) -> None:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": "EC-8500",
                "site_id": "1",
                "assembly_point": "Gate A8500",
                "reporting_means": "radio then phone",
                "verified_date": "2027-01-04",
                "verified_by": "Nadia8500",
                "review_interval_days": "7",
                "notes": "",
            },
        )
        card_pk = self.sql("SELECT id FROM emergency_cards")[0][0]
        for contact_id, name, role, phone in (
            ("CT-8500-A", "Amal8500", "site manager", "0100-8500"),
            ("CT-8500-O", "Omar8500", "first aider", "0101-8500"),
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
        body = self.get_ok("/emergency-card")
        self.assertIn("Live cards: 1", body)
        self.assertIn("live contacts: 2", body)
        self.assertIn("2027-01-11", body)

        omar_pk = self.sql(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-8500-O'"
        )[0][0]
        contact_path = f"/emergency-card/{card_pk}/contact/{omar_pk}"
        self.act(contact_path, "withdraw", "entered twice8500", "Mona8500")
        self.assertIn("live contacts: 1", self.get_ok("/emergency-card"))
        self.act(contact_path, "restore", "gate log confirmed8500", "Layla8500")
        self.assertIn("live contacts: 2", self.get_ok("/emergency-card"))
        detail = self.get_ok(f"/emergency-card/{card_pk}")
        self.assertIn("entered twice8500", detail)
        self.assertIn("gate log confirmed8500", detail)

        card_path = f"/emergency-card/{card_pk}"
        self.act(card_path, "withdraw", "site paused8500", "Mona8500")
        body = self.get_ok("/emergency-card")
        self.assertIn("Live cards: 0", body)
        self.assertIn("sites without a live card: 1", body)
        self.act(card_path, "restore", "site resumed8500", "Layla8500")
        body = self.get_ok("/emergency-card")
        self.assertIn("Live cards: 1", body)
        self.assertIn("sites without a live card: 0", body)
        detail = self.get_ok(card_path)
        for needle in (
            "entered twice8500",
            "gate log confirmed8500",
            "site paused8500",
            "site resumed8500",
            "Mona8500",
            "Layla8500",
        ):
            self.assertIn(needle, detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/emergency-card.csv"))))
        self.assertEqual(len(rows), 2)
        omar = next(r for r in rows if r["contact_id"] == "CT-8500-O")
        self.assertIn("entered twice8500", omar["contact_correction_note"])
        self.assertIn("gate log confirmed8500", omar["contact_correction_note"])
        self.assertIn("site paused8500", omar["card_correction_note"])
        self.assertIn("site resumed8500", omar["card_correction_note"])
        self.assertEqual(omar["card_status"], "live")
        self.assertEqual(omar["contact_status"], "live")
        self.assertEqual(omar["next_review_due"], "2027-01-11")

        self.act(card_path, "withdraw", "wrong site8500", "Mona8500")
        self.assertIn("Live cards: 0", self.get_ok("/emergency-card"))
        detail = self.get_ok(card_path)
        for needle in ("site paused8500", "site resumed8500", "wrong site8500"):
            self.assertIn(needle, detail)
