"""Site text field limits.

The site name is capped at 300 characters, but the address, NAICS and
EIN fields capped nothing, so a pasted column shift stored a
100,500-character street address whole and it then printed on the
300A summary and the ITA file. Street address and industry
description are capped at 1000, city/state/ZIP/NAICS/EIN at 300,
refused by name saving nothing; values exactly at the limit record
whole. Hand calc: 1001 > 1000 refused, 1000 records; 301 > 300
refused, 300 records; stored sites at the end = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BASE = {
    "name": "Quay2160",
    "is_establishment": "1",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "opened_date": "2027-04-01",
}

OVER = [
    ("street_address", "Street address", 1001, 1000),
    ("industry_description", "Industry description", 1001, 1000),
    ("city", "City", 301, 300),
    ("state", "State", 301, 300),
    ("zip", "ZIP", 301, 300),
    ("naics_code", "NAICS code", 301, 300),
    ("ein_number", "EIN", 301, 300),
]


class SiteTextLimits2160Tests(unittest.TestCase):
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

    def test_over_limit_fields_refused_nothing_saved(self):
        for field, label, length, limit in OVER:
            status, _h, body = self.c.post(
                "/sites", dict(BASE, **{field: "x" * length})
            )
            self.assertTrue(status.startswith("200"), (field, status))
            self.assertIn(label, body)
            self.assertIn(f"{length} characters", body)
            self.assertIn(f"limit is {limit}", body)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)], field)

    def test_boundary_lengths_record_whole(self):
        status, _h, _b = self.c.post(
            "/sites",
            dict(
                BASE,
                street_address="s" * 1000,
                industry_description="i" * 1000,
                city="c" * 300,
            ),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT length(street_address),"
                " length(industry_description), length(city) FROM sites"
            ),
            [(1000, 1000, 300)],
        )

    def test_edit_over_limit_refused_old_value_kept(self):
        status, _h, _b = self.c.post("/sites", dict(BASE, street_address="1 Yard Rd"))
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.c.post(
            "/sites/1", dict(BASE, street_address="x" * 1001)
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("1001 characters", body)
        self.assertEqual(
            self.sql("SELECT street_address FROM sites WHERE id=1"),
            [("1 Yard Rd",)],
        )


if __name__ == "__main__":
    unittest.main()
