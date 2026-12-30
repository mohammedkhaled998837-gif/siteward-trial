"""A follow-up done date is a day that happened: not after today,
not before its incident.

Hand expectation (today 2026-12-30, incident 2026-12-20):
- Creating a done item dated 2027-06-01 (after today) is refused
  by name and saves nothing; done 2026-12-01 (before the
  incident) likewise.
- Done 2026-12-25 records: 25 - 20 = 5 completion days.
- Completing an open item with done_date 2027-06-01 is refused
  and it stays open; completing 2026-12-29 records:
  29 - 20 = 9 days. Median of 5 and 9 is (5 + 9) / 2 = 7 days,
  done percent 100.00%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupDoneDateReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Date Site",
                "street_address": "3 Ladder Way",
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
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            ("Worker", 1, "2026-12-20", "Fell from ladder", "C-1"),
        )
        conn.commit()
        conn.close()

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

    def create(self, **over: str) -> str:
        fields = {
            "followup_id": "FU-1",
            "incident_id": "1",
            "item": "Witness statements",
            "owner": "Owner",
            "due_date": "2027-01-09",
            "status": "done",
            "done_date": "2026-12-25",
            "done_by": "Owner",
            "evidence_note": "Statements signed",
            "notes": "",
        }
        fields.update(over)
        return self.post_ok("/incident-followups", fields)

    def test_done_date_happened(self) -> None:
        body = self.create(done_date="2027-06-01")
        self.assertIn("2027-06-01", body)
        self.assertIn("after today", body)
        body = self.create(done_date="2026-12-01")
        self.assertIn("before the incident", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incident_followups"), [(0,)])
        self.create()
        self.create(
            followup_id="FU-2",
            item="Root cause review",
            status="open",
            done_date="",
            done_by="",
            evidence_note="",
        )
        pk2 = self.sql("SELECT id FROM incident_followups WHERE followup_id='FU-2'")[0][
            0
        ]
        body = self.post_ok(
            f"/incident-followups/{pk2}",
            {
                "form": "complete",
                "done_date": "2027-06-01",
                "done_by": "Owner",
                "evidence_note": "Review signed",
            },
        )
        self.assertIn("after today", body)
        self.assertEqual(
            self.sql(f"SELECT status FROM incident_followups WHERE id={int(pk2)}"),
            [("open",)],
        )
        self.post_ok(
            f"/incident-followups/{pk2}",
            {
                "form": "complete",
                "done_date": "2026-12-29",
                "done_by": "Owner",
                "evidence_note": "Review signed",
            },
        )
        status, _h, body = self.c.request("GET", "/incident-followups")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("median completion: 7 days across 2 live done items", body)
        self.assertIn("done percent: 100.00%", body)


if __name__ == "__main__":
    unittest.main()
