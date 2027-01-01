"""Company edit resubmitted with the recorded values is refused.

Worked figures first (today 2027-01-11):
- Steel2710, subcontractor, contact Dana2710, scope steel
  erection: 1 company, 0 edited audit events.
- The edit form is prefilled, so resubmitting it unchanged
  must be refused by name and write no audit event: the
  count stays 0 and the record stands.
- A real correction, contact Dana2710 -> Dana Adel2710,
  is accepted: exactly 1 edited event naming old -> new.
- Resubmitting that corrected form unchanged is refused
  again and the event count stays 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanySameEditWd2710Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Own2710 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2710",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(
            "/companies",
            {
                "name": "Steel2710",
                "kind": "subcontractor",
                "contact": "Dana2710",
                "scope": "steel erection",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.company = self.sql("SELECT id FROM companies")[0][0]

    def sql(self, query: str) -> list[tuple]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query).fetchall()
        finally:
            conn.close()

    def edited_events(self) -> int:
        return self.sql(
            "SELECT COUNT(*) FROM audit_log WHERE entity='company' AND event='edited'"
        )[0][0]

    def test_same_edit_refused_real_edit_stands(self) -> None:
        same = {
            "name": "Steel2710",
            "kind": "subcontractor",
            "contact": "Dana2710",
            "scope": "steel erection",
        }
        status, _h, body = self.c.post(f"/companies/{self.company}/edit", same)
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("already stands", body)
        self.assertEqual(self.edited_events(), 0)
        self.assertEqual(
            self.sql("SELECT name, kind, contact, scope FROM companies"),
            [("Steel2710", "subcontractor", "Dana2710", "steel erection")],
        )

        corrected = dict(same, contact="Dana Adel2710")
        status, _h, body = self.c.post(f"/companies/{self.company}/edit", corrected)
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.edited_events(), 1)
        detail = self.sql(
            "SELECT detail FROM audit_log WHERE entity='company' AND event='edited'"
        )[0][0]
        self.assertIn("Dana2710", detail)
        self.assertIn("Dana Adel2710", detail)

        status, _h, body = self.c.post(f"/companies/{self.company}/edit", corrected)
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("already stands", body)
        self.assertEqual(self.edited_events(), 1)


if __name__ == "__main__":
    unittest.main()
