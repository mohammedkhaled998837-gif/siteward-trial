"""QUEUE job 30: pending subcontractor orientation stays named.

Hand calculation first (today 2027-01-11):
- Session SO-2343 at Alpha Yard for Steel2343 Ltd, held
  2027-01-08. No orientation expiry or refresher interval is
  recorded anywhere in the program (docs state 29 CFR
  1926.21(b)(2) names none), so nothing here invents one.
- Sara Nasser (welder) has not acknowledged: 2027-01-11 minus
  2027-01-08 = 3 days since the session, still pending. She
  must be named on Today (the morning list) with the company,
  site, session date, and the 3 days, and reopening the app
  on the same database must keep her listed.
- Omar Adel (rigger) acknowledged 2027-01-08 by signed sheet:
  live 2, acknowledged 1, not acknowledged 1, 50.00%. He must
  not be on the pending card.
- Recording Sara's acknowledgement on 2027-01-11 from the
  session screen clears only her from Today; the session then
  reads acknowledged 2, not acknowledged 0, 100.00%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SubOrientationMorningQ30Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-2343",
                "site_id": "1",
                "company_name": "Steel2343 Ltd",
                "session_date": "2027-01-08",
                "presenter": "Layla Mansour",
                "topics": "site rules, emergency assembly",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        self.session_pk = conn.execute(
            "SELECT id FROM sub_orientation_sessions WHERE session_id='SO-2343'"
        ).fetchone()[0]
        conn.close()
        self.attendee("AT-2343-S", "Sara Nasser", "welder", "not_acknowledged", "", "")
        self.attendee(
            "AT-2343-O",
            "Omar Adel",
            "rigger",
            "acknowledged",
            "2027-01-08",
            "signed sheet",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def attendee(
        self,
        attendee_id: str,
        person_name: str,
        trade: str,
        acknowledgement: str,
        ack_date: str,
        ack_method: str,
    ) -> None:
        self.post_ok(
            f"/subcontractor-orientation/{self.session_pk}",
            {
                "form": "add_attendee",
                "attendee_id": attendee_id,
                "person_name": person_name,
                "trade": trade,
                "acknowledgement": acknowledgement,
                "ack_date": ack_date,
                "ack_method": ack_method,
            },
        )

    def test_pending_orientation_on_today_until_acknowledged(self) -> None:
        detail = self.get_ok(f"/subcontractor-orientation/{self.session_pk}")
        self.assertIn("acknowledged: 1", detail)
        self.assertIn("not acknowledged: 1", detail)
        self.assertIn("50.00%", detail)

        today = self.get_ok("/")
        self.assertIn("Subcontractor orientation pending", today)
        self.assertIn("Sara Nasser", today)
        self.assertIn("Steel2343 Ltd", today)
        self.assertIn("Alpha Yard", today)
        self.assertIn("2027-01-08", today)
        self.assertIn("3 days since the session", today)
        self.assertIn("acknowledgement still pending", today)
        card = today.split("Subcontractor orientation pending", 1)[1].split(
            "</div>", 1
        )[0]
        self.assertNotIn("Omar Adel", card)

        # Reopening the app on the same database keeps her listed.
        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today_again = self.get_ok("/", reopened)
        self.assertIn("Sara Nasser", today_again)
        self.assertIn("3 days since the session", today_again)

        conn = sqlite3.connect(self.db)
        sara_pk = conn.execute(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-2343-S'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/subcontractor-orientation/{self.session_pk}/attendee/{sara_pk}",
            {
                "form": "correct",
                "person_name": "Sara Nasser",
                "trade": "welder",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-11",
                "ack_method": "signed sheet",
                "reason": "Signed at the gate",
                "actor": "Layla Mansour",
                "event_date": "2027-01-11",
            },
        )
        today_after = self.get_ok("/")
        self.assertNotIn("Sara Nasser", today_after)
        detail_after = self.get_ok(f"/subcontractor-orientation/{self.session_pk}")
        self.assertIn("acknowledged: 2", detail_after)
        self.assertIn("not acknowledged: 0", detail_after)
        self.assertIn("100.00%", detail_after)


if __name__ == "__main__":
    unittest.main()
