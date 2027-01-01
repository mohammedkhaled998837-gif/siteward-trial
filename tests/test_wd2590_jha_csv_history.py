"""JHA correction history named in CSV export (wd2590).

Hand calculation first (today 2027-01-11): JHA-2590 prepared
2027-01-05 by "Danna2590", location "North dekc2590", one step,
reviewed by "Omarr2590" on 2027-01-06, signed by "Mnoa2590" on
2027-01-07, review due 2027-04-05. Standing: signed, revision 1,
steps 1, overdue review 0. Correcting preparer, reviewer, signer
and location, each with a written reason, leaves status, revision,
dates and due date standing, and the CSV correction_note column
names every old -> new with its reason. Blank and no-reason
corrections are refused by name and store nothing. Before the fix
the corrections lived only in the on-screen history, so the CSV
showed corrected names as if first recorded.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaCsvHistory2590Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Deck Site2590",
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
                "jha_id": "JHA-2590",
                "site_id": "1",
                "task": "Deck pour2590",
                "location": "North dekc2590",
                "prepared_by": "Danna2590",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-05",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "add_step",
                "step": "Place concrete2590",
                "hazard": "Fall from deck2590",
                "control_kind": "engineering",
                "controls": "Guardrail2590",
                "responsible": "Omar2590",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "review",
                "reviewer": "Omarr2590",
                "review_date": "2027-01-06",
                "review_notes": "Checked2590",
            },
        )
        self.post_ok(
            "/jha/1",
            {"form": "sign", "signer": "Mnoa2590", "sign_date": "2027-01-07"},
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

    def test_correction_history_named_in_csv(self) -> None:
        # Blank / no-reason refused, nothing stored.
        for fields, needle in (
            (
                {"form": "correct_prepared_by", "prepared_by": "", "reason": "x2590"},
                "prepared_by is empty",
            ),
            (
                {
                    "form": "correct_prepared_by",
                    "prepared_by": "Dana2590",
                    "reason": "",
                },
                "reason is empty",
            ),
        ):
            _status, _h, body = self.c.post("/jha/1", fields)
            self.assertIn(needle, str(body))
        self.assertIn("Prepared by Danna2590", self.get_ok("/jha/1"))

        self.post_ok(
            "/jha/1",
            {
                "form": "correct_prepared_by",
                "prepared_by": "Dana2590",
                "reason": "preparer name misspelled2590",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "correct_reviewer",
                "reviewer": "Omar2590",
                "reason": "reviewer name misspelled2590",
                "actor": "Dana2590",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "correct_signer",
                "signer": "Mona2590",
                "reason": "signer name misspelled2590",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "correct_location",
                "location": "North deck2590",
                "reason": "location misspelled2590",
                "actor": "Dana2590",
                "event_date": "2027-01-11",
            },
        )

        page = self.get_ok("/jha/1")
        self.assertIn("Status: <b>signed</b> (revision 1)", page)
        self.assertIn("Review due 2027-04-05", page)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/jha/1.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["status"], "signed")
        self.assertEqual(row["revision"], "1")
        self.assertEqual(row["prepared_by"], "Dana2590")
        self.assertEqual(row["reviewer"], "Omar2590")
        self.assertEqual(row["signer"], "Mona2590")
        self.assertEqual(row["location"], "North deck2590")
        self.assertEqual(row["review_due_date"], "2027-04-05")
        note = row["correction_note"]
        for needle in (
            "Danna2590",
            "Dana2590",
            "preparer name misspelled2590",
            "Omarr2590",
            "Omar2590",
            "reviewer name misspelled2590",
            "Mnoa2590",
            "Mona2590",
            "signer name misspelled2590",
            "North dekc2590",
            "North deck2590",
            "location misspelled2590",
        ):
            self.assertIn(needle, note)


if __name__ == "__main__":
    unittest.main()
