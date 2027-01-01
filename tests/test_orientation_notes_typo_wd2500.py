"""Orientation session notes typo corrected from the session screen.

Hand calculation first (today 2027-01-11):
- Session SO-2500 on 2027-01-08, presenter Dana2500, notes
  recorded as "Use Gate 3 2500" but the crew was told Gate 4.
- Amal2500 acknowledged 2027-01-08; Omar2500 not acknowledged:
  live 2, acknowledged 1, not acknowledged 1, 50.00%.
- Correcting the notes with a written reason must name old and
  new on the session screen and carry the corrected notes in
  the CSV, with the counts and session date standing.
- The same correction without a reason is refused and nothing
  is stored.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OrientationNotesTypoWd2500Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Orientation Site2500",
                "street_address": "1 Orientation Way",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_session_notes_corrected_counts_stand(self) -> None:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-2500",
                "site_id": "1",
                "company_name": "Steel2500 Ltd",
                "session_date": "2027-01-08",
                "presenter": "Dana2500",
                "topics": "site rules2500",
                "notes": "Use Gate 3 2500",
            },
        )
        pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-2500-A",
                "person_name": "Amal2500",
                "trade": "steel fixer",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-08",
                "ack_method": "signed sheet",
            },
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-2500-O",
                "person_name": "Omar2500",
                "trade": "rigger",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("50.00%", detail)
        self.assertIn("Use Gate 3 2500", detail)

        correct = {
            "form": "correct",
            "company_name": "Steel2500 Ltd",
            "session_date": "2027-01-08",
            "presenter": "Dana2500",
            "topics": "site rules2500",
            "notes": "Use Gate 4 2500",
            "reason": "Gate number written wrong2500",
            "actor": "Dana2500",
            "event_date": "2027-01-11",
        }
        # Without a reason the correction is refused, nothing stored.
        status, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk}", {**correct, "reason": ""}
        )
        self.assertIn("reason", body.lower(), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT notes FROM sub_orientation_sessions"),
            [("Use Gate 3 2500",)],
        )

        self.post_ok(f"/subcontractor-orientation/{pk}", correct)
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Use Gate 4 2500", detail)
        # Old and new named in the correction history.
        self.assertIn("notes Use Gate 3 2500 -&gt; Use Gate 4 2500", detail)
        self.assertIn("Gate number written wrong2500", detail)
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("acknowledged: 1", detail)
        self.assertIn("not acknowledged: 1", detail)
        self.assertIn("50.00%", detail)
        self.assertIn("2027-01-08", detail)

        rows = list(
            csv.reader(io.StringIO(self.get_ok("/subcontractor-orientation.csv")))
        )
        self.assertIn("notes", rows[0])
        notes_col = rows[0].index("notes")
        self.assertEqual([row[notes_col] for row in rows[1:]], ["Use Gate 4 2500"] * 2)


if __name__ == "__main__":
    unittest.main()
