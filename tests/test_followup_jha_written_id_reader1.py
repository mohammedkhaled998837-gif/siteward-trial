"""A written record id reads by its value, padding included.

Hand expectation (site 1, incident 1 on 2026-12-20, today
2026-12-30):
- A follow-up whose incident_id is 5000 zeros before 1 is the
  number 1: it records on incident 1, open, due 2027-01-09.
- incident_id written as 5000 nines, and as superscript two,
  names no incident: refused by name, nothing saved.
- A JHA whose site_id is 5000 zeros before 1 records at site 1;
  site_id written as 5000 nines is refused by name, no JHA saved.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

PADDED_ONE = "0" * 5000 + "1"
HUGE_NINES = "9" * 5000


class FollowupJhaWrittenIdReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Written Id Site",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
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

    def test_written_ids_read_by_value(self) -> None:
        followup = {
            "followup_id": "FU-1",
            "incident_id": PADDED_ONE,
            "item": "Witness statements",
            "owner": "Owner",
            "due_date": "2027-01-09",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        status, _h, body = self.c.post("/incident-followups", followup)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT incident_id, status FROM incident_followups"),
            [(1, "open")],
        )
        for bad in (HUGE_NINES, "²"):
            status, _h, body = self.c.post(
                "/incident-followups",
                {**followup, "followup_id": "FU-2", "incident_id": bad},
            )
            self.assertTrue(status.startswith("200"), (status, body[-400:]))
            self.assertIn("is not a recorded incident", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incident_followups"), [(1,)])

        jha = {
            "jha_id": "JHA-1",
            "site_id": PADDED_ONE,
            "task": "Roof work",
            "location": "Roof",
            "prepared_by": "Owner",
            "prepared_date": "2026-12-29",
            "review_due_date": "2027-06-29",
        }
        status, _h, body = self.c.post("/jha", jha)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT site_id, status FROM job_hazard_analyses"),
            [(1, "draft")],
        )
        status, _h, body = self.c.post(
            "/jha", {**jha, "jha_id": "JHA-2", "site_id": HUGE_NINES}
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("is not a recorded site", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM job_hazard_analyses"), [(1,)])


if __name__ == "__main__":
    unittest.main()
