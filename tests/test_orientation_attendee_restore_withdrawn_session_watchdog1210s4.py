"""A withdrawn orientation attendee restored onto its withdrawn
session is refused naming the session.

Hand calculation first (today 2027-01-11): session SO-1210S4
2027-01-06; Amal1210S4 acknowledged 2027-01-06, Omar1210S4 not
acknowledged: live 2, acknowledged 1. Withdraw Omar: live 1.
Withdraw the session: live sessions 0. Restore Omar while the
session is withdrawn: refused naming SO-1210S4 withdrawn, Omar
stays withdrawn, live attendees 1. Restore the session: live
sessions 1, live attendees 1, acknowledged 1. Restore Omar:
live attendees 2, acknowledged 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class AttendeeRestoreWithdrawnSession1210S4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S4",
                "street_address": "1 Way1210S4",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_restore_attendee_on_withdrawn_session_refused(self) -> None:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-1210S4",
                "site_id": "1",
                "company_name": "Steel1210S4",
                "session_date": "2027-01-06",
                "presenter": "Nadia1210S4",
                "topics": "site rules1210s4",
                "notes": "",
            },
        )
        pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-1210S4-A",
                "person_name": "Amal1210S4",
                "trade": "steel fixer",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-06",
                "ack_method": "signed sheet",
            },
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-1210S4-O",
                "person_name": "Omar1210S4",
                "trade": "welder",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("acknowledged: 1", detail)

        omar_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-1210S4-O'"
        )[0][0]
        event = {
            "reason": "Duplicate sheet1210s4",
            "actor": "Nadia1210S4",
            "event_date": "2027-01-11",
        }
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{omar_pk}",
            {"form": "withdraw", **event},
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 1", detail)

        self.post_ok(f"/subcontractor-orientation/{pk}", {"form": "withdraw", **event})
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_sessions WHERE withdrawn=0"),
            [(0,)],
        )

        status, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk}/attendee/{omar_pk}",
            {"form": "restore", **event},
        )
        self.assertIn("SO-1210S4", body, (status, body[-600:]))
        self.assertIn("withdrawn", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM sub_orientation_attendees "
                "WHERE attendee_id='AT-1210S4-O'"
            ),
            [(1,)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM sub_orientation_attendees WHERE withdrawn=0"
            ),
            [(1,)],
        )

        self.post_ok(f"/subcontractor-orientation/{pk}", {"form": "restore", **event})
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_sessions WHERE withdrawn=0"),
            [(1,)],
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 1", detail)
        self.assertIn("acknowledged: 1", detail)

        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{omar_pk}",
            {"form": "restore", **event},
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("acknowledged: 1", detail)


if __name__ == "__main__":
    unittest.main()
