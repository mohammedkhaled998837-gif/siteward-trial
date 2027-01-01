"""JHA withdraw/restore event dates: not before what they undo.

Hand numbers first (today 2027-01-11): JHA-2310S18 prepared
2027-01-05, reviewed 2027-01-06, signed 2027-01-07, 1 step,
history created/step added/reviewed/signed = 4 rows. Withdrawing
dated 2027-01-06 (before the sign-off) or 2027-01-04 (before
preparation) is refused naming the dates, nothing saved; dated
2027-01-08 it stands, history 5 rows. Restoring dated
2027-01-07 (before that withdrawal) is refused; dated
2027-01-08, the withdrawal day itself, it stands signed again,
history 6 rows.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaWithdrawRestoreEventDateMain2310S18Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S18",
                "street_address": "18 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-2310S18",
                "site_id": "1",
                "task": "Deck pour",
                "location": "Level 3 deck2310S18",
                "prepared_by": "Dina2310S18",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-10",
            },
        )
        self.pk = int(self.sql("SELECT id FROM job_hazard_analyses")[0][0])
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "add_step",
                "step": "Work at deck edge",
                "hazard": "Fall from edge",
                "control_kind": "engineering",
                "controls": "Guardrail",
                "responsible": "Foreman2310S18",
            },
        )
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "review",
                "reviewer": "Rana2310S18",
                "review_date": "2027-01-06",
                "review_notes": "Walked the deck",
            },
        )
        self.post_ok(
            f"/jha/{self.pk}",
            {"form": "sign", "signer": "Omar2310S18", "sign_date": "2027-01-07"},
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

    def post_refused(self, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(f"/jha/{self.pk}", fields)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        return str(body)

    def history_count(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM jha_history")[0][0])

    def status(self) -> str:
        return str(self.sql("SELECT status FROM job_hazard_analyses")[0][0])

    def test_withdraw_restore_not_before_what_they_undo(self) -> None:
        self.assertEqual(self.history_count(), 4)
        withdraw = {
            "form": "withdraw",
            "reason": "Entered twice2310S18",
            "actor": "Mona2310S18",
        }
        body = self.post_refused(dict(withdraw, event_date="2027-01-06"))
        self.assertIn("2027-01-06", body)
        self.assertIn("2027-01-07", body)
        body = self.post_refused(dict(withdraw, event_date="2027-01-04"))
        self.assertIn("2027-01-04", body)
        self.assertIn("2027-01-07", body)
        self.assertEqual(self.status(), "signed")
        self.assertEqual(self.history_count(), 4)

        self.post_ok(f"/jha/{self.pk}", dict(withdraw, event_date="2027-01-08"))
        self.assertEqual(self.status(), "withdrawn")
        self.assertEqual(self.history_count(), 5)

        restore = {
            "form": "restore",
            "reason": "Deck plan confirmed2310S18",
            "actor": "Omar2310S18",
        }
        body = self.post_refused(dict(restore, event_date="2027-01-07"))
        self.assertIn("2027-01-07", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.status(), "withdrawn")
        self.assertEqual(self.history_count(), 5)

        self.post_ok(f"/jha/{self.pk}", dict(restore, event_date="2027-01-08"))
        self.assertEqual(self.status(), "signed")
        self.assertEqual(self.history_count(), 6)


if __name__ == "__main__":
    unittest.main()
