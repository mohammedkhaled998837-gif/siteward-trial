"""Site edit with recorded values refused.

Hand calculation first (today 2027-01-11): site North5100 opened
2027-01-04, city typed "Cairro5100", own establishment, own log,
one year or longer. Sites = 1, site "edited" audit events = 0.
Resubmitting the edit form with every recorded value must be
refused by name and write no history. Correcting the city to
Cairo5100 writes one audit line naming old -> new; resubmitting
that form is refused, audit events still 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FIELDS = {
    "name": "North5100",
    "street_address": "1 Gate road5100",
    "city": "Cairro5100",
    "state": "ST5100",
    "zip": "51000",
    "naics_code": "236220",
    "industry_description": "Construction5100",
    "ein_number": "51-0005100",
    "size_code": "21",
    "establishment_type": "1",
    "is_establishment": "1",
    "opened_date": "2027-01-04",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "shared_log_with": "",
}


class SiteSameEditWd5100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post("/sites", dict(FIELDS))
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple = ()) -> list:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def edited_events(self) -> list:
        return self.sql(
            "SELECT detail FROM audit_log WHERE entity='site' "
            "AND entity_id='1' AND event='edited' ORDER BY id"
        )

    def test_identical_site_edit_refused_no_false_history(self) -> None:
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(1,)])
        self.assertEqual(self.edited_events(), [])

        status, _h, body = self.c.post("/sites/1", dict(FIELDS))
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("North5100", body)
        self.assertIn("already stands", body)
        self.assertEqual(self.edited_events(), [])
        self.assertEqual(
            self.sql("SELECT name, city, opened_date FROM sites"),
            [("North5100", "Cairro5100", "2027-01-04")],
        )

        fixed = dict(FIELDS, city="Cairo5100")
        status, _h, body = self.c.post("/sites/1", fixed)
        self.assertTrue(status.startswith("303"), (status, body))
        events = self.edited_events()
        self.assertEqual(len(events), 1, events)
        self.assertIn("Cairro5100", events[0][0])
        self.assertIn("Cairo5100", events[0][0])

        status, _h, body = self.c.post("/sites/1", dict(fixed))
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("already stands", body)
        self.assertEqual(len(self.edited_events()), 1)
        self.assertEqual(
            self.sql("SELECT name, city FROM sites"),
            [("North5100", "Cairo5100")],
        )


if __name__ == "__main__":
    unittest.main()
