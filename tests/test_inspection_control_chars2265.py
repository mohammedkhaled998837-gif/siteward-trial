"""Inspection round form refuses control characters by name.

The length caps guard size, but a pasted binary column shift froze
NUL/escape bytes into the inspector, area and notes printed on the
Inspections list and the round page. A control character (Unicode
category Cc) in any of those fields is refused naming the field and
the character code, saving nothing; tab stays allowed, newline
stays allowed in notes, and ordinary text records as before.

A clean Arabic inspector name records whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionControlCharTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1))
        self.c = Client(self.app)
        self.c.request("GET", "/settings")  # creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay')")
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def rounds(self):
        conn = sqlite3.connect(self.db)
        count = conn.execute("SELECT COUNT(*) FROM inspections").fetchone()[0]
        row = conn.execute(
            "SELECT inspector, area, notes FROM inspections ORDER BY id"
        ).fetchall()
        conn.close()
        return count, row

    def post(self, **over):
        form = {
            "site_id": "1",
            "inspection_date": "2046-11-01",
            "inspector": "Insp",
            "area": "Deck",
            "status": "done",
            "notes": "walked",
        }
        form.update(over)
        return self.c.post("/inspections", form)

    def test_control_chars_refused_by_name_nothing_saved(self):
        for over, field, code in (
            ({"inspector": "Insp\x00x"}, "Inspector", "U+0000"),
            ({"area": "Deck\x07x"}, "Area / trade", "U+0007"),
            ({"notes": "walked\x1bx"}, "Notes", "U+001B"),
        ):
            status, _h, body = self.post(**over)
            # This form re-renders with its error block (200), the
            # same refusal shape as its length caps; it must not
            # redirect as if the round had recorded.
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(field, body)
            self.assertIn(code, body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.rounds(), (0, []))

    def test_clean_round_records_whole(self):
        status, _h, _b = self.post(
            inspector="سارة",
            area="Deck\twest",
            notes="line one\nline two",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.rounds(),
            (1, [("سارة", "Deck\twest", "line one\nline two")]),
        )


if __name__ == "__main__":
    unittest.main()
