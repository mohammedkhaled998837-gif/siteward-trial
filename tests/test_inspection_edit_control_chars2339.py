"""Inspection correction refuses control characters by name.

Creating a round refuses control characters (Unicode category Cc) in
the inspector, area and notes, but correcting the same round stored
them whole, splitting the inspector identity from the same person
typed clean. The correction door now refuses by name naming the
field and the character code, saving nothing; tab stays allowed,
newline stays allowed in notes, and ordinary text records as before.

A clean Arabic inspector name records whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionEditControlCharTests(unittest.TestCase):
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
        status, _h, _b = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2046-11-01",
                "inspector": "Insp",
                "area": "Deck",
                "status": "done",
                "notes": "walked",
            },
        )
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self):
        os.unlink(self.db)

    def round_row(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT inspector, area, notes FROM inspections WHERE id=1"
        ).fetchone()
        audits = conn.execute(
            "SELECT COUNT(*) FROM audit_log WHERE entity='inspection'"
            " AND event='edited'"
        ).fetchone()[0]
        conn.close()
        return row, audits

    def edit(self, **over):
        form = {
            "site_id": "1",
            "inspection_date": "2046-11-01",
            "inspector": "Insp",
            "area": "Deck",
            "status": "done",
            "notes": "walked",
        }
        form.update(over)
        return self.c.post("/inspections/1/edit", form)

    def test_control_chars_refused_by_name_nothing_saved(self):
        for over, field, code in (
            ({"inspector": "Insp\x00x"}, "Inspector", "U+0000"),
            ({"area": "Deck\x07x"}, "Area / trade", "U+0007"),
            ({"notes": "walked\x1bx"}, "Notes", "U+001B"),
            # Trailing whitespace control characters: strip would
            # hide them, the guard reads the value as typed.
            ({"inspector": "Insp\x0b"}, "Inspector", "U+000B"),
            ({"area": "Deck\x0c"}, "Area / trade", "U+000C"),
        ):
            status, _h, body = self.edit(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(field, body)
            self.assertIn(code, body)
            self.assertEqual(self.round_row(), (("Insp", "Deck", "walked"), 0), over)

    def test_all_poisoned_fields_named_at_once(self):
        status, _h, body = self.edit(
            inspector="Insp\x02x", area="Deck\x03x", notes="walked\x04x"
        )
        self.assertTrue(status.startswith("200"), status)
        for code in ("U+0002", "U+0003", "U+0004"):
            self.assertIn(code, body)
        self.assertEqual(self.round_row(), (("Insp", "Deck", "walked"), 0))

    def test_clean_correction_records_whole(self):
        status, _h, _b = self.edit(
            inspector="سارة",
            area="Deck\twest",
            notes="line one\nline two",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.round_row(),
            (("سارة", "Deck\twest", "line one\nline two"), 1),
        )


if __name__ == "__main__":
    unittest.main()
