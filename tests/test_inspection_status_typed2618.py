"""Inspection status choice is read as typed on create and edit.

Status is a closed choice (planned/done) on the round form. An
unoffered typed value used to be refused without naming it, so the
manager could not see which value was at fault, and a whitespace
control character around a real choice was refused without naming
the character. Only planned or done records; anything else is
refused naming Status and the typed value (or its U+XXXX code),
and nothing is saved.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionStatusTypedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 1)))
        self.c.request("GET", "/settings")  # creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay2618')")
        conn.commit()
        conn.close()
        self.base = {
            "site_id": "1",
            "inspection_date": "2027-04-01",
            "inspector": "Insp2618",
            "area": "Deck2618",
            "notes": "walk2618",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def statuses(self):
        conn = sqlite3.connect(self.db)
        out = [r[0] for r in conn.execute("SELECT status FROM inspections ORDER BY id")]
        conn.close()
        return out

    def create(self, status):
        return self.c.post("/inspections", dict(self.base, status=status))

    def edit(self, status):
        return self.c.post("/inspections/1/edit", dict(self.base, status=status))

    def test_create_typed_status_refused_named_nothing_saved(self):
        # Hand calc: six poisoned values, each refused naming Status
        # and the typed value or code; rounds stay 0 throughout.
        for typed, named in (
            ("banana", "banana"),
            ("DONE", "DONE"),
            ("\x0bplanned", "U+000B"),
            ("done\x85", "U+0085"),
            ("planned\x0c", "U+000C"),
            ("<script>2618", "&lt;script&gt;2618"),
        ):
            status, _h, body = self.create(typed)
            self.assertTrue(status.startswith("200"), (typed, status))
            text = (
                body
                if isinstance(body, str)
                else (body if isinstance(body, str) else body.decode())
            )
            self.assertIn("Status", text, typed)
            self.assertIn(named, text, typed)
            self.assertEqual(self.statuses(), [], typed)
        # Empty stays the required-choice refusal, still 0 rounds.
        status, _h, body = self.create("")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn(
            "planned or already done",
            (body if isinstance(body, str) else body.decode()),
        )
        self.assertEqual(self.statuses(), [])
        # Clean planned records exactly one round, stored planned.
        status, _h, _b = self.create("planned")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.statuses(), ["planned"])

    def test_edit_typed_status_refused_named_row_unchanged(self):
        status, _h, _b = self.create("planned")
        self.assertTrue(status.startswith("303"), status)
        # Hand calc: poisoned edits refused named; the one round
        # stays planned after every refusal.
        for typed, named in (
            ("DONE", "DONE"),
            ("banana", "banana"),
            ("\x0bdone", "U+000B"),
            ("planned\x85", "U+0085"),
        ):
            status, _h, body = self.edit(typed)
            self.assertTrue(status.startswith("200"), (typed, status))
            text = (
                body
                if isinstance(body, str)
                else (body if isinstance(body, str) else body.decode())
            )
            self.assertIn("Status", text, typed)
            self.assertIn(named, text, typed)
            self.assertEqual(self.statuses(), ["planned"], typed)
        # Empty stays the required-choice refusal, row unchanged.
        status, _h, body = self.edit("")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn(
            "planned or done", (body if isinstance(body, str) else body.decode())
        )
        self.assertEqual(self.statuses(), ["planned"])
        # Clean done records, stored done.
        status, _h, _b = self.edit("done")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.statuses(), ["done"])


if __name__ == "__main__":
    unittest.main()
