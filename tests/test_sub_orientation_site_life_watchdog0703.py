"""Orientation session corrected or restored outside site life.

Hand calculation first (today 2027-01-11): Alpha0703 opened
2026-12-01 and closed 2027-01-08. Session SO-0703 held
2027-01-07 stands with 2 live attendees, both pending
acknowledgement (0 acknowledged, 2 pending). Correcting its date to 2027-01-09
(after closure) or to 2026-11-30 (before opening) is refused
naming Alpha0703 and the closure/opening date; the session date
stands 2027-01-07 and the counts stand 2 live, 0 acknowledged,
2 pending. Beta0703 opened 2026-12-01: session SO-0704 dated
2027-01-09 stands while Beta0703 is open, is withdrawn, then
Beta0703 closes 2027-01-08; restoring SO-0704 is refused
naming Beta0703 and 2027-01-08, it stays withdrawn and live
sessions at Beta0703 stay 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SubOrientationSiteLifeWatchdog0703Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0703", "Beta0703"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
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

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def session(
        self, session_id: str, site_id: str, session_date: str
    ) -> dict[str, str]:
        return {
            "session_id": session_id,
            "site_id": site_id,
            "company_name": "Steel0703 Ltd",
            "session_date": session_date,
            "presenter": "Nadia0703",
            "topics": "site rules, emergency assembly",
            "notes": "",
        }

    def correct(self, session_date: str) -> dict[str, str]:
        return {
            "form": "correct",
            "company_name": "Steel0703 Ltd",
            "session_date": session_date,
            "presenter": "Nadia0703",
            "topics": "site rules, emergency assembly",
            "notes": "",
            "reason": "date typed wrong0703",
            "actor": "Dina0703",
            "event_date": "2027-01-11",
        }

    def event(self, form: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": "entered twice0703",
            "actor": "Dina0703",
            "event_date": "2027-01-11",
        }

    def test_correct_and_restore_outside_site_life_refused(self) -> None:
        self.post_ok(
            "/subcontractor-orientation", self.session("SO-0703", "1", "2027-01-07")
        )
        self.post_ok(
            "/subcontractor-orientation/1",
            {
                "form": "add_attendee",
                "attendee_id": "AT-0703-A",
                "person_name": "Amal0703",
                "trade": "steel fixer",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        self.post_ok(
            "/subcontractor-orientation/1",
            {
                "form": "add_attendee",
                "attendee_id": "AT-0703-B",
                "person_name": "Sara0703",
                "trade": "welder",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0703"},
        )
        self.refused(
            "/subcontractor-orientation/1",
            self.correct("2027-01-09"),
            "Alpha0703",
            "2027-01-08",
        )
        self.refused(
            "/subcontractor-orientation/1",
            self.correct("2026-11-30"),
            "Alpha0703",
            "2026-12-01",
        )
        self.assertEqual(
            self.sql("SELECT session_date FROM sub_orientation_sessions WHERE id=1"),
            [("2027-01-07",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*), SUM(acknowledgement='acknowledged'), "
                "SUM(acknowledgement='not_acknowledged') "
                "FROM sub_orientation_attendees WHERE withdrawn=0"
            ),
            [(2, 0, 2)],
        )
        self.post_ok(
            "/subcontractor-orientation", self.session("SO-0704", "2", "2027-01-09")
        )
        self.post_ok("/subcontractor-orientation/2", self.event("withdraw"))
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0703"},
        )
        self.refused(
            "/subcontractor-orientation/2",
            self.event("restore"),
            "Beta0703",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM sub_orientation_sessions "
                "WHERE site_id=2 AND withdrawn=0"
            ),
            [(0,)],
        )


if __name__ == "__main__":
    unittest.main()
