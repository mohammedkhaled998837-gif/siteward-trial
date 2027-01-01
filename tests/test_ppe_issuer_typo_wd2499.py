"""PPE issuer name typo.

Hand calculation first (today 2027-01-11):
- PPE-2499 gloves for Ana2499, issued 2026-12-14, entered
  interval 30 days -> replacement due 2027-01-13, live, not
  overdue.
- Issuer recorded "Danna2499"; the store log says "Dana2499".
- Correcting only the spelling (same interval 30 resubmitted)
  with a written reason must keep due 2027-01-13 and the live
  status standing, name the old spelling and reason on the
  issue page, and /ppe.csv must carry issued_by Dana2499 with
  replacement_due 2027-01-13.
- Blank issuer, the same name, and no reason are refused by
  name and store nothing: issued_by stays Dana2499 afterwards.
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


class PpeIssuerTypoWd2499Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "PPE Site2499",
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
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W2499-1','Ana2499',1)"
        )
        conn.commit()
        conn.close()
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-2499",
                "employee_id": "W2499-1",
                "item": "Gloves2499",
                "specification": "Cut-resistant, size L",
                "issued_date": "2026-12-14",
                "issued_by": "Danna2499",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def row(self) -> Any:
        conn = sqlite3.connect(self.db)
        found = conn.execute(
            "SELECT issued_by, replacement_interval_days FROM ppe_issues"
        ).fetchone()
        conn.close()
        return found

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "replacement_interval_days": "30",
            "issued_by": "Dana2499",
            "reason": "spelling on the store log2499",
            "actor": "Lead2499",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post("/ppe/1", fields)
        return str(status), str(body)

    def test_issuer_typo_corrected_due_stands(self) -> None:
        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.row(), ("Dana2499", 30))

        detail = self.get_ok("/ppe/1")
        self.assertIn("by Dana2499", detail)
        self.assertIn("Danna2499", detail)
        self.assertIn("spelling on the store log2499", detail)
        self.assertIn("replacement due 2027-01-13", detail)
        self.assertIn("Status: <b>live</b>", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/ppe.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["issued_by"], "Dana2499")
        self.assertEqual(rows[0]["replacement_due"], "2027-01-13")
        self.assertEqual(rows[0]["status"], "live")

        for over, needle in (
            ({"issued_by": ""}, "issued_by is empty"),
            ({"issued_by": "Dana2499"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            status, body = self.correct(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body)
            self.assertEqual(self.row(), ("Dana2499", 30))


if __name__ == "__main__":
    unittest.main()
