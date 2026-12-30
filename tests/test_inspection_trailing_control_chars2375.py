"""Inspection round form refuses trailing whitespace control chars.

The create door strips every value before the control-character
check, and strip removes VT/FF/NEL, so an inspector, area or notes
value ending in one of those bytes silently recorded as the clean
text instead of being refused by name like an internal NUL/BEL/ESC.
The guard must read the value as typed: a whitespace control
character at either end is refused naming the field and the code,
saving nothing; tab stays allowed, newline stays allowed in notes,
and clean Arabic records whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionTrailingControlCharTests(unittest.TestCase):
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
            "inspector": "Insp2375",
            "area": "Deck2375",
            "status": "done",
            "notes": "walked2375",
        }
        form.update(over)
        return self.c.post("/inspections", form)

    def test_trailing_whitespace_control_chars_refused_by_name(self):
        for over, field, code in (
            ({"inspector": "Insp2375\x0b"}, "Inspector", "U+000B"),
            ({"area": "Deck2375\x0c"}, "Area / trade", "U+000C"),
            ({"notes": "\x85walked2375"}, "Notes", "U+0085"),
            ({"notes": "walked2375\x0b"}, "Notes", "U+000B"),
        ):
            status, _h, body = self.post(**over)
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
