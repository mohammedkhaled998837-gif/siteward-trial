"""Orientation correction with recorded values is refused.

Worked figures first (today 2027-01-11): session SO-2750 on
2027-01-08 presented by Dana2750; Sara2750 acknowledged
2027-01-08, Omar2750 not acknowledged: live 2, acknowledged 1,
not 1, 50.00%. Resubmitting the session or attendee correction
form with every recorded value must be refused by name and write
no history; a real presenter correction still works once, and
resubmitting it is refused with the history unchanged.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OrientationSameCorrection2750Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Orientation Site2750",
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

    def test_same_correction_refused(self) -> None:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-2750",
                "site_id": "1",
                "company_name": "Steel2750 Ltd",
                "session_date": "2027-01-08",
                "presenter": "Dana2750",
                "topics": "site rules2750",
                "notes": "",
            },
        )
        pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-2750-S",
                "person_name": "Sara2750",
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
                "attendee_id": "AT-2750-O",
                "person_name": "Omar2750",
                "trade": "rigger",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("50.00%", detail)

        same_session = {
            "form": "correct",
            "company_name": "Steel2750 Ltd",
            "session_date": "2027-01-08",
            "presenter": "Dana2750",
            "topics": "site rules2750",
            "notes": "",
            "reason": "resubmitted2750",
            "actor": "Lead2750",
            "event_date": "2027-01-11",
        }
        self.post_refused(
            f"/subcontractor-orientation/{pk}", same_session, "already stands"
        )
        self.assertEqual(
            self.sql("SELECT correction_note FROM sub_orientation_sessions"),
            [("",)],
        )

        attendee_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-2750-S'"
        )[0][0]
        self.post_refused(
            f"/subcontractor-orientation/{pk}/attendee/{attendee_pk}",
            {
                "form": "correct",
                "person_name": "Sara2750",
                "trade": "welder",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-08",
                "ack_method": "signed sheet",
                "reason": "resubmitted2750",
                "actor": "Lead2750",
                "event_date": "2027-01-11",
            },
            "already stands",
        )
        self.assertEqual(
            self.sql(
                "SELECT correction_note FROM sub_orientation_attendees "
                "WHERE attendee_id='AT-2750-S'"
            ),
            [("",)],
        )

        real = {**same_session, "presenter": "Dana Adel2750", "reason": "full name2750"}
        self.post_ok(f"/subcontractor-orientation/{pk}", real)
        note = self.sql("SELECT correction_note FROM sub_orientation_sessions")[0][0]
        self.assertIn("presenter Dana2750 -> Dana Adel2750", note)
        self.post_refused(f"/subcontractor-orientation/{pk}", real, "already stands")
        self.assertEqual(
            self.sql("SELECT correction_note FROM sub_orientation_sessions"),
            [(note,)],
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("50.00%", detail)


if __name__ == "__main__":
    unittest.main()
