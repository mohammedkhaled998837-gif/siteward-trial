"""Assembly-point card review due today named on Today.

Hand expectation, written before running. Today 2027-01-11.
- Alpha Yard2443 card EC-2443, assembly point Gate A2443,
  verified 2026-12-12, manager-entered interval 30 days -> next
  review due 2027-01-11, due today, not yet overdue.
- Beta Yard2443 card EC2-2443, verified 2026-12-13, interval 30
  -> due 2027-01-12, not named.
- Gamma Yard2443 card EC3-2443, verified 2026-12-11, interval 30
  -> due 2027-01-10, 1 day overdue.
Today must name EC-2443 as due today until it is re-verified from
its screen; reopening the app keeps it. Re-verifying on
2027-01-11 makes the next due 2027-02-10 and clears only it;
EC3-2443 stays named overdue.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class AssemblyDueTodayWd2443Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha Yard2443", "Beta Yard2443", "Gamma Yard2443"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-300:]))

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def card(self, card_id: str, site_id: str, point: str, verified: str) -> None:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": card_id,
                "site_id": site_id,
                "assembly_point": point,
                "reporting_means": "radio then phone",
                "verified_date": verified,
                "verified_by": "Nadia2443",
                "review_interval_days": "30",
                "notes": "",
            },
        )
        # A live card with no live contact is named on Today
        # (596b775f); give each card a contact so only the
        # review-due naming is under test.
        pk = self.sql(f"SELECT id FROM emergency_cards WHERE card_id='{card_id}'")[0][0]
        self.post_ok(
            f"/emergency-card/{pk}",
            {
                "form": "add_contact",
                "contact_id": f"CT-{card_id}",
                "person_name": "Nadia",
                "role": "warden",
                "phone": "0100",
                "duty_note": "",
            },
        )

    def test_due_today_assembly_card_named_until_reverified(self) -> None:
        self.card("EC-2443", "1", "Gate A2443", "2026-12-12")
        self.card("EC2-2443", "2", "Gate B2443", "2026-12-13")
        self.card("EC3-2443", "3", "Gate C2443", "2026-12-11")

        home = self.today()
        self.assertIn("Assembly point review due today", home)
        self.assertIn("EC-2443", home)
        self.assertIn("Gate A2443", home)
        self.assertIn("Alpha Yard2443", home)
        self.assertIn("2027-01-11", home)
        self.assertIn("due today", home)
        self.assertNotIn("EC2-2443", home)
        self.assertNotIn("Gate B2443", home)
        self.assertIn("EC3-2443", home)
        self.assertIn("1 day overdue", home)

        # Reopening the app keeps the due-today card named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("EC-2443", self.today())

        # Re-verify Alpha from its screen: due 2027-02-10, clears
        # only it; Gamma stays overdue.
        alpha_pk = self.sql("SELECT id FROM emergency_cards WHERE card_id='EC-2443'")[
            0
        ][0]
        self.post_ok(
            f"/emergency-card/{alpha_pk}",
            {
                "form": "correct",
                "assembly_point": "Gate A2443",
                "reporting_means": "radio then phone",
                "verified_date": "2027-01-11",
                "verified_by": "Nadia2443",
                "review_interval_days": "30",
                "reason": "Assembly point and numbers checked2443",
                "actor": "Nadia2443",
                "event_date": "2027-01-11",
            },
        )
        home = self.today()
        self.assertNotIn("EC-2443", home)
        self.assertNotIn("Gate A2443", home)
        self.assertIn("EC3-2443", home)
        status, _h, body = self.c.request("GET", "/emergency-card")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-02-10", body)
