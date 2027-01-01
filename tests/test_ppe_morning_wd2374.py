"""PPE past its replacement date stays named on Today.

Hand first, today 2027-01-11:
- PPE-2374 gloves for Ana2374, issued 2026-12-10, entered
  interval 30 days -> replacement due 2027-01-09, 2 days overdue.
- PPE2-2374 hard hat for Ben2374, issued 2027-01-05, interval
  30 -> due 2027-02-04, current, absent from the card.
Reopening the app keeps PPE-2374 named; recording a replacement
issue today clears only that item.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeMorningWd2374Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "PPE Site2374",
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
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,1)",
            [("W2374-1", "Ana2374"), ("W2374-2", "Ben2374")],
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def issue(self, **over: str) -> None:
        fields = {
            "issue_id": "PPE-2374",
            "employee_id": "W2374-1",
            "item": "Gloves2374",
            "specification": "Cut-resistant, size L",
            "issued_date": "2026-12-10",
            "issued_by": "Store2374",
            "replacement_interval_days": "30",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/ppe", fields)

    def card(self, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        start = body.find("PPE replacements overdue")
        self.assertGreaterEqual(start, 0, body[-500:])
        end = body.find("<div class='card'>", start)
        return body[start : end if end > start else len(body)]

    def test_overdue_named_until_replaced(self) -> None:
        self.issue()
        self.issue(
            issue_id="PPE2-2374",
            employee_id="W2374-2",
            item="Hard hat2374",
            specification="Type I, size M",
            issued_date="2027-01-05",
        )

        card = self.card()
        self.assertIn("PPE-2374", card)
        self.assertIn("Gloves2374", card)
        self.assertIn("Ana2374", card)
        self.assertIn("2027-01-09", card)
        self.assertIn("2 days overdue", card)
        self.assertNotIn("PPE2-2374", card)
        self.assertNotIn("Ben2374", card)

        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("PPE-2374", self.card(reopened))

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM ppe_issues WHERE issue_id='PPE-2374'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/ppe/{pk}",
            {
                "form": "replace",
                "new_issue_id": "PPE3-2374",
                "specification": "Cut-resistant, size L",
                "issued_date": "2027-01-11",
                "issued_by": "Store2374",
                "replacement_interval_days": "30",
                "reason": "Worn through",
            },
        )
        card = self.card()
        self.assertNotIn("PPE-2374", card)
        self.assertNotIn("PPE2-2374", card)
