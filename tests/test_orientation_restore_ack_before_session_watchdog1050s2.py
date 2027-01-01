"""Restoring an orientation attendee whose acknowledgement
predates the (corrected) session date is refused.

Hand calculation first (today 2027-01-11): session SO-1050S2
2027-01-06; Amal1050S2 acknowledged 2027-01-06, Omar1050S2 not
acknowledged: live 2, acknowledged 1, 50.00%. Withdraw Amal:
live 1, acknowledged 0. Correct session to 2027-01-08: stands.
Restore Amal: refused naming AT-1050S2-A, 2027-01-06 and
2027-01-08; still withdrawn, live 1, acknowledged 0. Correct
session back to 2027-01-06, restore stands: live 2, 50.00%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class RestoreAckBeforeSession1050S2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S2",
                "street_address": "1 Way1050S2",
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

    def test_restore_ack_before_session_refused(self) -> None:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-1050S2",
                "site_id": "1",
                "company_name": "Steel1050S2",
                "session_date": "2027-01-06",
                "presenter": "Nadia1050S2",
                "topics": "site rules1050s2",
                "notes": "",
            },
        )
        pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-1050S2-A",
                "person_name": "Amal1050S2",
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
                "attendee_id": "AT-1050S2-O",
                "person_name": "Omar1050S2",
                "trade": "welder",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("acknowledged: 1", detail)
        self.assertIn("50.00%", detail)

        amal_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-1050S2-A'"
        )[0][0]
        event = {
            "reason": "Duplicate sheet1050s2",
            "actor": "Nadia1050S2",
            "event_date": "2027-01-11",
        }
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{amal_pk}",
            {"form": "withdraw", **event},
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 1", detail)
        self.assertIn("acknowledged: 0", detail)

        def correct_session(day: str) -> None:
            self.post_ok(
                f"/subcontractor-orientation/{pk}",
                {
                    "form": "correct",
                    "company_name": "Steel1050S2",
                    "session_date": day,
                    "presenter": "Nadia1050S2",
                    "topics": "site rules1050s2",
                    "notes": "",
                    **event,
                },
            )

        correct_session("2027-01-08")
        status, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk}/attendee/{amal_pk}",
            {"form": "restore", **event},
        )
        self.assertIn("AT-1050S2-A", body, (status, body[-600:]))
        self.assertIn("2027-01-06", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM sub_orientation_attendees "
                "WHERE attendee_id='AT-1050S2-A'"
            ),
            [(1,)],
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 1", detail)
        self.assertIn("acknowledged: 0", detail)

        correct_session("2027-01-06")
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{amal_pk}",
            {"form": "restore", **event},
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("acknowledged: 1", detail)
        self.assertIn("50.00%", detail)


if __name__ == "__main__":
    unittest.main()
