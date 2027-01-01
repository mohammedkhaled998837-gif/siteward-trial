"""Gate board: a respelled re-entry is the same person and company.

Hand calculation first (board day 2027-01-11):
- G-45000A "Ann 45000" (Steel 45000) in 08:00, out 12:00.
- G-45000B "ann  45000" (steel  45000, lowercase, double spaces)
  in 13:00, out 14:00: same person and company, second entry.
- G-45000C Omar45000 (Build45000) in 09:00, no sign-out.
Board: entries 3, departures 2, carried in 0, present that day 3,
still on site 1, share 33.33%, distinct people 2, distinct
companies 2, withdrawn 0. CSV in rows 3, out rows 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "street_address": "1 Gate Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2027-01-04",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}


class GateBoardRespelledWd45000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "North45000", **SITE})
        self.entry(
            "G-45000A",
            "Ann 45000",
            "Steel 45000",
            "2027-01-11 08:00",
            "2027-01-11 12:00",
        )
        # Sign A out before the respelled re-entry: one person is
        # not on site twice at once.
        self.post_ok(
            f"/visitors/{self.pk('G-45000A')}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 12:00",
                "actor": "Gate45000",
            },
        )
        self.entry(
            "G-45000B",
            "ann  45000",
            "steel  45000",
            "2027-01-11 13:00",
            "2027-01-11 14:00",
        )
        self.post_ok(
            f"/visitors/{self.pk('G-45000B')}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 14:00",
                "actor": "Gate45000",
            },
        )
        self.entry(
            "G-45000C",
            "Omar45000",
            "Build45000",
            "2027-01-11 09:00",
            "2027-01-11 16:00",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def pk(self, entry_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM visitor_entries WHERE entry_id=?", (entry_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(
        self,
        entry_id: str,
        person: str,
        company: str,
        entry_at: str,
        expected: str,
    ) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": "1",
                "person_name": person,
                "kind": "visitor",
                "company": company,
                "host": "Host45000",
                "purpose": "Gate work45000",
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Dina45000",
                "notes": "",
            },
        )

    def test_respelled_reentry_counts_once(self) -> None:
        body = self.get_ok("/gate-board?asof=2027-01-11")
        for needle in (
            "entries: 3",
            "departures: 2",
            "carried in: 0",
            "present that day: 3",
            "still on site at end of day: 1",
            "still-on-site share: 33.33%",
            "distinct people: 2",
            "distinct companies: 2",
            "withdrawn: 0",
        ):
            self.assertIn(needle, body)
        rows = list(
            csv.reader(io.StringIO(self.get_ok("/gate-board.csv?asof=2027-01-11")))
        )
        kinds = [r[2] for r in rows[1:]]
        self.assertEqual(kinds.count("in"), 3, rows)
        self.assertEqual(kinds.count("out"), 2, rows)


if __name__ == "__main__":
    unittest.main()
