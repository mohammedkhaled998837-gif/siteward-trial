"""Orientation correction history reaches the CSV export.

Hand calculation first (today 2027-01-11): session SO-2502 on
2027-01-08, presenter written Danna2502, correct Dana2502.
Saraa2502 (correct Sara2502) acknowledged 2027-01-08, Omar2502
not acknowledged: live 2, acknowledged 1, not 1, 50.00%.
Correcting both names with written reasons moves no count or
date; the page and the CSV name old -> new and the reason.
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


class OrientationCsvHistory2502Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Orientation Site2502",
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

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_correction_history_in_csv(self) -> None:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-2502",
                "site_id": "1",
                "company_name": "Steel2502 Ltd",
                "session_date": "2027-01-08",
                "presenter": "Danna2502",
                "topics": "site rules2502",
                "notes": "",
            },
        )
        pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-2502-S",
                "person_name": "Saraa2502",
                "trade": "welder",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-08",
                "ack_method": "signed sheet",
            },
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-2502-O",
                "person_name": "Omar2502",
                "trade": "rigger",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("acknowledged: 1", detail)
        self.assertIn("not acknowledged: 1", detail)
        self.assertIn("50.00%", detail)

        correct = {
            "form": "correct",
            "company_name": "Steel2502 Ltd",
            "session_date": "2027-01-08",
            "presenter": "Dana2502",
            "topics": "site rules2502",
            "reason": "presenter spelling2502",
            "actor": "Lead2502",
            "event_date": "2027-01-11",
        }
        # Blank presenter and no reason refused, nothing stored.
        self.post_refused(
            f"/subcontractor-orientation/{pk}",
            {**correct, "presenter": ""},
            "presenter is empty",
        )
        self.post_refused(
            f"/subcontractor-orientation/{pk}", {**correct, "reason": ""}, "reason"
        )
        self.assertEqual(
            self.sql("SELECT presenter FROM sub_orientation_sessions"),
            [("Danna2502",)],
        )
        self.post_ok(f"/subcontractor-orientation/{pk}", correct)

        attendee_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-2502-S'"
        )[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{attendee_pk}",
            {
                "form": "correct",
                "person_name": "Sara2502",
                "trade": "welder",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-08",
                "ack_method": "signed sheet",
                "reason": "attendee spelling2502",
                "actor": "Lead2502",
                "event_date": "2027-01-11",
            },
        )

        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("presented by Dana2502", detail)
        self.assertIn("presenter Danna2502 -&gt; Dana2502", detail)
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("50.00%", detail)

        rows = list(
            csv.DictReader(io.StringIO(self.get_ok("/subcontractor-orientation.csv")))
        )
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row["presenter"], "Dana2502")
            self.assertIn("Danna2502", row["session_correction_note"])
            self.assertIn("presenter spelling2502", row["session_correction_note"])
        sara = next(r for r in rows if r["attendee_id"] == "AT-2502-S")
        self.assertEqual(sara["person_name"], "Sara2502")
        self.assertIn("Saraa2502", sara["attendee_correction_note"])
        self.assertIn("attendee spelling2502", sara["attendee_correction_note"])
