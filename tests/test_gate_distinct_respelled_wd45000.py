"""Gate board distinct people/companies: respelling counts once.

Hand calculation first (board day 2027-01-11):
- G1-45000: "Mona 45000" (Acme 45000) in 08:00, out 12:00.
- G2-45000: "mona  45000" (acme  45000) in again 13:00, out
  14:00 — same person, same company, second entry.
- G3-45000: Omar45000 (BuildCo45000) in 09:00, still on site.
Board: entries 3, departures 2, carried in 0, present 3, still
on site 1, share 33.33%, distinct people 2 (Mona, Omar),
distinct companies 2 (Acme, BuildCo), withdrawn 0.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GateDistinctRespelledWd45000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha45000",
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
            },
        )
        self.entry("G1-45000", "Mona 45000", "Acme 45000", "2027-01-11 08:00")
        self.sign_out("G1-45000", "2027-01-11 12:00")
        self.entry("G2-45000", "mona  45000", "acme  45000", "2027-01-11 13:00")
        self.sign_out("G2-45000", "2027-01-11 14:00")
        self.entry("G3-45000", "Omar45000", "BuildCo45000", "2027-01-11 09:00")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def pk(self, entry_id: str) -> int:
        import sqlite3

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

    def entry(self, entry_id: str, person: str, company: str, entry_at: str) -> None:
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
                "expected_departure": "2027-01-11 16:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina45000",
                "notes": "",
            },
        )

    def sign_out(self, entry_id: str, departed_at: str) -> None:
        self.post_ok(
            f"/visitors/{self.pk(entry_id)}",
            {"form": "sign_out", "departed_at": departed_at, "actor": "Gate45000"},
        )

    def test_respelled_person_and_company_count_once(self) -> None:
        status, _h, body = self.c.request("GET", "/gate-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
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


if __name__ == "__main__":
    unittest.main()
