"""JHA withdraw and restore named in CSV export (wd10800).

Hand calculation first (today 2027-01-11): JHA-10800 prepared
2027-01-05 by Dana10800, one step, reviewed by Omar10800 on
2027-01-06, signed by Mona10800 on 2027-01-07, review due
2027-04-05. Standing: signed, revision 1, steps 1. Withdraw on
2027-01-10 by Mona10800, reason "entered twice10800": status
withdrawn. Restore on 2027-01-11 by Omar10800, reason "deck plan
confirmed10800": status signed again, revision 1, steps 1, and the
CSV correction_note names both events with actor, date and reason,
so the restored analysis does not read as never withdrawn outside
the screen. A second withdraw on 2027-01-11 by Layla10800, reason
"wrong deck10800": status withdrawn and the CSV names all three
events in order. Before the fix the CSV joined only '* corrected'
history rows, so withdrawn and restored never reached it.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaWithdrawCsvHistory10800Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Deck Site10800",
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
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-10800",
                "site_id": "1",
                "task": "Deck pour10800",
                "location": "North deck10800",
                "prepared_by": "Dana10800",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-05",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "add_step",
                "step": "Place concrete10800",
                "hazard": "Fall from deck10800",
                "control_kind": "engineering",
                "controls": "Guardrail10800",
                "responsible": "Omar10800",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "review",
                "reviewer": "Omar10800",
                "review_date": "2027-01-06",
                "review_notes": "Checked10800",
            },
        )
        self.post_ok(
            "/jha/1",
            {"form": "sign", "signer": "Mona10800", "sign_date": "2027-01-07"},
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def csv_row(self) -> dict[str, str]:
        status, _h, body = self.c.request("GET", "/jha/1.csv")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        rows = list(csv.DictReader(io.StringIO(str(body))))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_withdraw_and_restore_named_in_csv(self) -> None:
        row = self.csv_row()
        self.assertEqual(row["status"], "signed")
        self.assertEqual(row["revision"], "1")

        self.post_ok(
            "/jha/1",
            {
                "form": "withdraw",
                "reason": "entered twice10800",
                "actor": "Mona10800",
                "event_date": "2027-01-10",
            },
        )
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        self.assertIn("entered twice10800", row["correction_note"])

        self.post_ok(
            "/jha/1",
            {
                "form": "restore",
                "reason": "deck plan confirmed10800",
                "actor": "Omar10800",
                "event_date": "2027-01-11",
            },
        )
        row = self.csv_row()
        self.assertEqual(row["status"], "signed")
        self.assertEqual(row["revision"], "1")
        note = row["correction_note"]
        self.assertIn("withdrawn", note)
        self.assertIn("entered twice10800", note)
        self.assertIn("Mona10800", note)
        self.assertIn("2027-01-10", note)
        self.assertIn("restored", note)
        self.assertIn("deck plan confirmed10800", note)
        self.assertIn("Omar10800", note)
        self.assertIn("2027-01-11", note)

        self.post_ok(
            "/jha/1",
            {
                "form": "withdraw",
                "reason": "wrong deck10800",
                "actor": "Layla10800",
                "event_date": "2027-01-11",
            },
        )
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        note = row["correction_note"]
        self.assertLess(note.index("entered twice10800"), note.index("deck plan"))
        self.assertLess(note.index("deck plan"), note.index("wrong deck10800"))
        self.assertIn("Layla10800", note)
