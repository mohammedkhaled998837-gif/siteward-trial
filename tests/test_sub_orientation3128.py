"""Subcontractor orientation roster and acknowledgement.

Hand calculation first (today 2027-01-11):
- Session SO-3128 on 2027-01-08, company Steel3128 Ltd.
- Amal3128 and Omar3128 acknowledged 2027-01-08 (signed sheet);
  Sara3128 and Dan3128 not acknowledged.
  Live 4, acknowledged 2, not acknowledged 2, 50.00%, pending
  named Sara3128 and Dan3128.
- Correct Sara3128 to acknowledged 2027-01-11: 3/1, 75.00%.
- Withdraw Dan3128: live 3, acknowledged 3, not 0, 100.00%.
  Restore: live 4, 75.00% again.
- An empty session's percent is undefined, not zero.
- Export header + 4 attendee rows, formula cells escaped.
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


class SubOrientation3128Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Orientation Site3128",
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

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def session(self, **over: str) -> dict[str, str]:
        fields = {
            "session_id": "SO-3128",
            "site_id": "1",
            "company_name": "Steel3128 Ltd",
            "session_date": "2027-01-08",
            "presenter": "Nadia3128",
            "topics": "site rules, emergency assembly, permits3128",
            "notes": "",
        }
        fields.update(over)
        return fields

    def attendee(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "add_attendee",
            "attendee_id": "AT-3128-A",
            "person_name": "Amal3128",
            "trade": "steel fixer",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-08",
            "ack_method": "signed sheet",
        }
        fields.update(over)
        return fields

    def test_roster_acknowledgement_and_export(self) -> None:
        # Blank company refused by name, nothing saved.
        self.post_refused(
            "/subcontractor-orientation",
            self.session(company_name=""),
            "company_name",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_sessions"), [(0,)]
        )

        self.post_ok("/subcontractor-orientation", self.session())
        pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]

        # Empty roster: percent undefined, not zero.
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 0", detail)
        self.assertIn("undefined", detail)

        # Same session ID twice (any case) refused.
        self.post_refused(
            "/subcontractor-orientation",
            self.session(session_id="so-3128"),
            "already recorded",
        )

        self.post_ok(f"/subcontractor-orientation/{pk}", self.attendee())
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            self.attendee(
                attendee_id="AT-3128-O",
                person_name="Omar3128",
                trade="=SUM(A1)",
            ),
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            self.attendee(
                attendee_id="AT-3128-S",
                person_name="Sara3128",
                trade="welder",
                acknowledgement="not_acknowledged",
                ack_date="",
                ack_method="",
            ),
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            self.attendee(
                attendee_id="AT-3128-D",
                person_name="Dan3128",
                trade="rigger",
                acknowledgement="not_acknowledged",
                ack_date="",
                ack_method="",
            ),
        )

        # Refusals save nothing.
        self.post_refused(
            f"/subcontractor-orientation/{pk}",
            self.attendee(attendee_id="at-3128-a", person_name="Other3128"),
            "already recorded",
        )
        self.post_refused(
            f"/subcontractor-orientation/{pk}",
            self.attendee(attendee_id="AT-3128-X", person_name="amal3128"),
            "already on this roster",
        )
        self.post_refused(
            f"/subcontractor-orientation/{pk}",
            self.attendee(
                attendee_id="AT-3128-Y",
                person_name="Blank3128",
                acknowledgement="",
            ),
            "acknowledgement",
        )
        self.post_refused(
            f"/subcontractor-orientation/{pk}",
            self.attendee(
                attendee_id="AT-3128-Z",
                person_name="NoDate3128",
                ack_date="",
            ),
            "ack_date",
        )
        self.post_refused(
            f"/subcontractor-orientation/{pk}",
            self.attendee(
                attendee_id="AT-3128-W",
                person_name="Early3128",
                ack_date="2027-01-07",
            ),
            "before the session",
        )
        self.post_refused(
            f"/subcontractor-orientation/{pk}",
            self.attendee(
                attendee_id="AT-3128-V",
                person_name="Carrying3128",
                acknowledgement="not_acknowledged",
            ),
            "not_acknowledged",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_attendees"), [(4,)]
        )

        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 4", detail)
        self.assertIn("acknowledged: 2", detail)
        self.assertIn("not acknowledged: 2", detail)
        self.assertIn("50.00%", detail)
        self.assertIn("Sara3128", detail)
        self.assertIn("Dan3128", detail)

        listing = self.get_ok("/subcontractor-orientation")
        self.assertIn("Live sessions: 1", listing)
        self.assertIn("pending acknowledgements: 2", listing)

        # Sara acknowledges late, corrected with a reason.
        sara_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-3128-S'"
        )[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{sara_pk}",
            {
                "form": "correct",
                "person_name": "Sara3128",
                "trade": "welder",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-11",
                "ack_method": "signed sheet",
                "reason": "Signed after toolbox3128",
                "actor": "Nadia3128",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("acknowledged: 3", detail)
        self.assertIn("not acknowledged: 1", detail)
        self.assertIn("75.00%", detail)
        self.assertIn("not_acknowledged -&gt; acknowledged", detail)

        # Withdraw Dan: 3 live, all acknowledged; restore: 75.00%.
        dan_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-3128-D'"
        )[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{dan_pk}",
            {
                "form": "withdraw",
                "reason": "Left site3128",
                "actor": "Nadia3128",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 3", detail)
        self.assertIn("100.00%", detail)
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{dan_pk}",
            {
                "form": "restore",
                "reason": "Back3128",
                "actor": "Nadia3128",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("75.00%", self.get_ok(f"/subcontractor-orientation/{pk}"))

        # Withdrawn session refuses new attendees until restored.
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "withdraw",
                "reason": "Session recorded twice3128",
                "actor": "Nadia3128",
                "event_date": "2027-01-11",
            },
        )
        self.post_refused(
            f"/subcontractor-orientation/{pk}",
            self.attendee(attendee_id="AT-3128-L", person_name="Late3128"),
            "withdrawn",
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "restore",
                "reason": "It was the only one3128",
                "actor": "Nadia3128",
                "event_date": "2027-01-11",
            },
        )

        # Export: header + 4 rows, formula cell escaped.
        body = self.get_ok("/subcontractor-orientation.csv")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        flat = [cell for row in rows for cell in row]
        self.assertIn("SO-3128", flat)
        self.assertIn("Steel3128 Ltd", flat)
        self.assertTrue(any(c.startswith("'=") for c in flat), flat)


if __name__ == "__main__":
    unittest.main()
