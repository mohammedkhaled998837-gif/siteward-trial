"""Visitor correction resubmitted with the recorded values.

Hand calculation first (today 2027-01-11):
- V-2600 visitor Amal2600 in 08:00, host Nadia2600, expected out
  12:00: check 13:00 on site 1, overdue 1.
- Correct expected departure 12:00 -> 14:00 with a written reason:
  check 13:00 on site 1, overdue 0; one correction in the history.
- Resubmitting the same correction form (same host Nadia2600, same
  expected departure 14:00) changes nothing, so it is refused by
  name and the history still holds exactly that one correction;
  counts stand at on site 1, overdue 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorSameCorrectionWd2600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Gate Site2600",
                "street_address": "1 Gate Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def test_identical_correction_refused_history_stands(self) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": "V-2600",
                "site_id": "1",
                "person_name": "Amal2600",
                "kind": "visitor",
                "company": "Acme2600",
                "host": "Nadia2600",
                "purpose": "Delivery2600",
                "entry_at": "2027-01-11 08:00",
                "expected_departure": "2027-01-11 12:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina2600",
                "notes": "",
            },
        )
        body = self.post_ok("/visitors", {"form": "check", "as_of": "2027-01-11 13:00"})
        self.assertIn("on site: 1", body)
        self.assertIn("overdue on site: 1", body)

        pk = self.sql("SELECT id FROM visitor_entries WHERE entry_id='V-2600'")[0][0]
        correction = {
            "form": "correct",
            "host": "Nadia2600",
            "expected_departure": "2027-01-11 14:00",
            "reason": "Meeting ran long2600",
            "actor": "Dina2600",
            "event_date": "2027-01-11",
        }
        self.post_ok(f"/visitors/{pk}", correction)
        note = self.sql(
            "SELECT correction_note FROM visitor_entries WHERE id=?", (pk,)
        )[0][0]
        self.assertIn("2027-01-11 12:00 -> 2027-01-11 14:00", note)

        status, _h, body = self.c.post(f"/visitors/{pk}", correction)
        self.assertIn("already stands", body, (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT correction_note FROM visitor_entries WHERE id=?", (pk,)),
            [(note,)],
        )
        body = self.post_ok("/visitors", {"form": "check", "as_of": "2027-01-11 13:00"})
        self.assertIn("on site: 1", body)
        self.assertIn("overdue on site: 0", body)


if __name__ == "__main__":
    unittest.main()
