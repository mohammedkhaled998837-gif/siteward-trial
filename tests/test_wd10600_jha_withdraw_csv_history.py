"""JHA withdraw/restore events named in CSV export (wd10600).

Hand calculation first (today 2027-01-11): JHA-10600 prepared
2027-01-05 by Dana10600, one step, reviewed by Omar10600 on
2027-01-06, signed by Mona10600 on 2027-01-07, review due
2027-04-05: status signed, revision 1, steps 1. Withdrawn
2027-01-10 by Mona10600 ("entered twice10600"), restored
2027-01-11 by Omar10600 ("sheet confirmed10600") back to signed
once, then withdrawn again 2027-01-11 by Layla10600
("wrong task10600"). The screen history names all three events,
so the CSV correction_note must name them too; before the fix it
carried only correction events, so a restored JHA read in the
export as if never withdrawn.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaWithdrawCsvHistory10600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Deck Site10600",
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
                "jha_id": "JHA-10600",
                "site_id": "1",
                "task": "Deck pour10600",
                "location": "North deck10600",
                "prepared_by": "Dana10600",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-05",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "add_step",
                "step": "Place concrete10600",
                "hazard": "Fall from deck10600",
                "control_kind": "engineering",
                "controls": "Guardrail10600",
                "responsible": "Omar10600",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "review",
                "reviewer": "Omar10600",
                "review_date": "2027-01-06",
                "review_notes": "Checked10600",
            },
        )
        self.post_ok(
            "/jha/1",
            {"form": "sign", "signer": "Mona10600", "sign_date": "2027-01-07"},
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

    def csv_row(self) -> dict[str, str]:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/jha/1.csv"))))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_withdraw_restore_named_in_csv(self) -> None:
        page = self.get_ok("/jha/1")
        self.assertIn("Status: <b>signed</b> (revision 1)", page)
        self.assertIn("Review due 2027-04-05", page)

        self.post_ok(
            "/jha/1",
            {
                "form": "withdraw",
                "reason": "entered twice10600",
                "actor": "Mona10600",
                "event_date": "2027-01-10",
            },
        )
        self.assertIn("Status: <b>withdrawn</b>", self.get_ok("/jha/1"))
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        self.assertIn("entered twice10600", row["correction_note"])

        self.post_ok(
            "/jha/1",
            {
                "form": "restore",
                "reason": "sheet confirmed10600",
                "actor": "Omar10600",
                "event_date": "2027-01-11",
            },
        )
        page = self.get_ok("/jha/1")
        self.assertIn("Status: <b>signed</b> (revision 1)", page)
        self.assertIn("entered twice10600", page)
        self.assertIn("sheet confirmed10600", page)
        row = self.csv_row()
        self.assertEqual(row["status"], "signed")
        self.assertEqual(row["revision"], "1")
        self.assertEqual(row["review_due_date"], "2027-04-05")
        note = row["correction_note"]
        for needle in (
            "entered twice10600",
            "Mona10600",
            "2027-01-10",
            "sheet confirmed10600",
            "Omar10600",
            "2027-01-11",
        ):
            self.assertIn(needle, note)

        self.post_ok(
            "/jha/1",
            {
                "form": "withdraw",
                "reason": "wrong task10600",
                "actor": "Layla10600",
                "event_date": "2027-01-11",
            },
        )
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        note = row["correction_note"]
        for needle in (
            "entered twice10600",
            "sheet confirmed10600",
            "wrong task10600",
            "Layla10600",
        ):
            self.assertIn(needle, note)
        self.assertLess(note.index("entered twice10600"), note.index("sheet"))
        self.assertLess(note.index("sheet confirmed10600"), note.index("wrong"))


if __name__ == "__main__":
    unittest.main()
