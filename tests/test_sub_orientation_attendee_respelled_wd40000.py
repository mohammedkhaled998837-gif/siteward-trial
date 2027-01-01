"""Respelled subcontractor orientation attendee is the same person.

Hand calculation first (today 2027-01-11):
- Session SO-40000 on 2027-01-08, company Steel40000 Ltd.
- "Amal 40000" acknowledged 2027-01-08; Omar40000 not
  acknowledged. Live 2, acknowledged 1, not 1, 50.00%.
- Adding "amal  40000" (lowercase, double space) as AT-40000-B
  is the same person: refused naming AT-40000-A, live stays 2.
- Correcting Omar40000's name to "amal  40000" likewise refused;
  Omar40000 stands, live 2, 50.00%.
- Withdraw Amal: live 1. Re-adding "amal  40000" as AT-40000-C
  stands (withdrawn does not block): live 2, acknowledged 1,
  50.00%.
- Restoring the original Amal refused naming AT-40000-C; live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SubOrientationAttendeeRespelledWd40000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Orientation Site40000",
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
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-40000",
                "site_id": "1",
                "company_name": "Steel40000 Ltd",
                "session_date": "2027-01-08",
                "presenter": "Nadia40000",
                "topics": "site rules40000",
                "notes": "",
            },
        )
        self.pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]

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

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def attendee(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "add_attendee",
            "attendee_id": "AT-40000-A",
            "person_name": "Amal 40000",
            "trade": "steel fixer",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-08",
            "ack_method": "signed sheet",
        }
        fields.update(over)
        return fields

    def attendee_pk(self, attendee_id: str) -> Any:
        return self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id=?",
            (attendee_id,),
        )[0][0]

    def test_respelled_attendee_refused_at_every_door(self) -> None:
        path = f"/subcontractor-orientation/{self.pk}"
        self.post_ok(path, self.attendee())
        self.post_ok(
            path,
            self.attendee(
                attendee_id="AT-40000-O",
                person_name="Omar40000",
                acknowledgement="not_acknowledged",
                ack_date="",
                ack_method="",
            ),
        )
        detail = self.get_ok(path)
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("50.00%", detail)

        # Same person respelled under a new ID: refused, named.
        self.post_refused(
            path,
            self.attendee(attendee_id="AT-40000-B", person_name="amal  40000"),
            "AT-40000-A",
        )
        self.assertIn("Live attendees: 2", self.get_ok(path))

        # Correcting Omar into the respelling: refused, Omar stands.
        omar_pk = self.attendee_pk("AT-40000-O")
        self.post_refused(
            f"{path}/attendee/{omar_pk}",
            {
                "form": "correct",
                "person_name": "amal  40000",
                "trade": "steel fixer",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
                "reason": "Name fix40000",
                "actor": "Nadia40000",
                "event_date": "2027-01-11",
            },
            "AT-40000-A",
        )
        self.assertEqual(
            self.sql(
                "SELECT person_name FROM sub_orientation_attendees "
                "WHERE attendee_id='AT-40000-O'"
            ),
            [("Omar40000",)],
        )

        # Withdrawn Amal does not block re-recording the respelling.
        amal_pk = self.attendee_pk("AT-40000-A")
        self.post_ok(
            f"{path}/attendee/{amal_pk}",
            {
                "form": "withdraw",
                "reason": "Entered twice40000",
                "actor": "Nadia40000",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live attendees: 1", self.get_ok(path))
        self.post_ok(
            path,
            self.attendee(attendee_id="AT-40000-C", person_name="amal  40000"),
        )
        detail = self.get_ok(path)
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("acknowledged: 1", detail)
        self.assertIn("50.00%", detail)

        # Restoring the original would list her twice: refused.
        self.post_refused(
            f"{path}/attendee/{amal_pk}",
            {
                "form": "restore",
                "reason": "Sheet confirmed40000",
                "actor": "Nadia40000",
                "event_date": "2027-01-11",
            },
            "AT-40000-C",
        )
        self.assertIn("Live attendees: 2", self.get_ok(path))


if __name__ == "__main__":
    unittest.main()
