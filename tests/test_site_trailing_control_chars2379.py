"""Site trailing control characters refused by name.

Internal control characters in the site fields are refused
naming the field and the character code, but the guard read the
stripped value, and strip removes VT, FF and NEL: a name ending
in VT and a city ending in FF silently recorded as the clean
text, on the establishment name and address printed on the 300A
summary and the ITA file. The guard now reads the value as
typed. Tab is whitespace and records; an Arabic name records as
before.

Hand calc: four poisoned creates refused, sites 0; one clean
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
    ("name", "Quay\x0b", "Site name", "U+000B"),
    ("street_address", "1 Yard Rd\x0c", "Street address", "U+000C"),
    ("city", "\x85Port", "City", "U+0085"),
    ("ein_number", "123456789\x0b", "EIN", "U+000B"),
]


class SiteTrailingControlCharsTests(unittest.TestCase):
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

    def test_trailing_control_characters_refused_nothing_saved(self):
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
        status, _h, body = self.c.post("/sites/1", dict(BASE, name="ميناء الشمال\x0c"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("U+000C", body)
        self.assertEqual(
            self.sql("SELECT name FROM sites WHERE id=1"),
            [("ميناء الشمال",)],
        )


if __name__ == "__main__":
    unittest.main()
