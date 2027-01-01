"""Company rename carries its orientation sessions (watchdog1016q6).

Hand calculation first (today 2027-01-11): site Alpha1016Q6 opened
2026-12-01; company Steel1016Q6 (subcontractor): companies 1.
Session OR1016Q6 names it respelled "steel1016q6" on 2027-01-08
with attendee A1016Q6 not acknowledged: live sessions 1, live
attendees 1, acknowledged 0, not acknowledged 1. Control session
OR1016Q6-B names Other1016Q6: live sessions 2. Renaming the
company to Steel1016Q6 Ltd must carry OR1016Q6 to the new name
(the pending acknowledgement is chased under the registered
name), leave OR1016Q6-B on Other1016Q6, and keep every count:
companies 1, live sessions 2, attendees 1, not acknowledged 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyRenameOrientationWatchdog1016q6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1016Q6",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/companies",
            {
                "name": "Steel1016Q6",
                "kind": "subcontractor",
                "contact": "Dana1016Q6",
                "scope": "steel1016q6",
            },
        )
        self.company = self.sql("SELECT id FROM companies")[0][0]
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "OR1016Q6",
                "site_id": "1",
                "company_name": "steel1016q6",
                "session_date": "2027-01-08",
                "presenter": "Layla1016Q6",
                "topics": "gates1016q6",
                "notes": "",
            },
        )
        pk = self.sql(
            "SELECT id FROM sub_orientation_sessions WHERE session_id='OR1016Q6'"
        )[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "A1016Q6",
                "person_name": "Mona1016Q6",
                "trade": "steel fixer",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "OR1016Q6-B",
                "site_id": "1",
                "company_name": "Other1016Q6",
                "session_date": "2027-01-08",
                "presenter": "Omar1016Q6",
                "topics": "cranes1016q6",
                "notes": "",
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

    def test_rename_carries_orientation_sessions(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_sessions WHERE withdrawn=0"),
            [(2,)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM sub_orientation_attendees "
                "WHERE withdrawn=0 AND acknowledgement='not_acknowledged'"
            ),
            [(1,)],
        )
        self.post_ok(
            f"/companies/{self.company}/edit",
            {
                "name": "Steel1016Q6 Ltd",
                "kind": "subcontractor",
                "contact": "Dana1016Q6",
                "scope": "steel1016q6",
            },
        )
        self.assertEqual(self.sql("SELECT name FROM companies"), [("Steel1016Q6 Ltd",)])
        self.assertEqual(
            self.sql(
                "SELECT session_id, company_name FROM "
                "sub_orientation_sessions ORDER BY session_id"
            ),
            [("OR1016Q6", "Steel1016Q6 Ltd"), ("OR1016Q6-B", "Other1016Q6")],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_sessions WHERE withdrawn=0"),
            [(2,)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM sub_orientation_attendees "
                "WHERE withdrawn=0 AND acknowledgement='not_acknowledged'"
            ),
            [(1,)],
        )
        listing = self.get_ok("/subcontractor-orientation")
        self.assertIn("Steel1016Q6 Ltd", listing)
        self.assertNotIn("steel1016q6", listing.replace("steel1016q6 scope", ""))
        export = self.get_ok("/subcontractor-orientation.csv")
        self.assertIn("Steel1016Q6 Ltd", export)
        self.assertIn("Other1016Q6", export)


if __name__ == "__main__":
    unittest.main()
