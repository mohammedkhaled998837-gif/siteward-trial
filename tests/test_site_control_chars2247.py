"""Site form control characters refused by name.

The site text fields are length-capped, but character class was
guarded nowhere: canonicalisation strips invisible format
characters and collapses whitespace only, so a name with a NUL
byte, a street address with BEL, a city with an ESC sequence, an
industry description with DEL and an EIN with BS all stored whole
-- printed on the 300A summary and the ITA file, and a name with a
control byte splitting identity from the same establishment typed
cleanly. Each is refused naming the field and the character code,
saving nothing, on create and on edit. Tab is whitespace and
records; an Arabic name records as before.

Hand calc: five poisoned creates refused, sites 0; one clean
create (Arabic name, tab in street) records, sites 1; one
poisoned edit refused, old name kept.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BASE = {
    "name": "Quay",
    "is_establishment": "1",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "opened_date": "2027-04-01",
}

POISONED = [
    ("name", "Quay\x00North", "Site name", "U+0000"),
    ("street_address", "1 Yard\x07Rd", "Street address", "U+0007"),
    ("city", "Port\x1bCity", "City", "U+001B"),
    ("industry_description", "Heavy\x7fcivil", "Industry description", "U+007F"),
    ("ein_number", "12\x083456789", "EIN", "U+0008"),
]


class SiteControlCharsTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def test_control_characters_refused_nothing_saved(self):
        for field, value, label, code in POISONED:
            status, _h, body = self.c.post("/sites", dict(BASE, **{field: value}))
            self.assertTrue(status.startswith("200"), (field, status))
            self.assertIn(label, body, field)
            self.assertIn(code, body, field)
            self.assertIn("nothing was saved", body, field)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)], field)

    def test_clean_arabic_and_tab_record_edit_poison_refused(self):
        status, _h, _b = self.c.post(
            "/sites",
            dict(BASE, name="ميناء الشمال", street_address="1\tYard Rd"),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT name FROM sites"), [("ميناء الشمال",)])
        status, _h, body = self.c.post("/sites/1", dict(BASE, name="ميناء\x1bالشمال"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("U+001B", body)
        self.assertEqual(
            self.sql("SELECT name FROM sites WHERE id=1"),
            [("ميناء الشمال",)],
        )


if __name__ == "__main__":
    unittest.main()
