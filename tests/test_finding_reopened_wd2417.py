"""Audit finding closed, then reopened on new evidence (QUEUE 28).

Hand calculation first (today 2027-01-11):
- Walk SW-2417 on 2027-01-05, finding F-2417-A due 2027-01-08,
  owner Omar2417. Closed 2027-01-09 by Manager2417, evidence
  "Rail refitted2417": open 0, closed 1, overdue 0.
- Reopened 2027-01-11, reason "Rail loose again2417": open 1,
  closed 0, overdue 1, age from the original due date =
  2027-01-11 - 2027-01-08 = 3 days overdue, not reset.
- The was-closed date, evidence and reopen reason stay named on
  the walk screen, on Today, and in the CSV export. Closing again
  with evidence clears Today.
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


class FindingReopenedWd2417Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site2417",
                "street_address": "1 Walk Way",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_reopened_finding_age_history_and_csv(self) -> None:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-2417",
                "site_id": "1",
                "walk_date": "2027-01-05",
                "walked_by": "Manager2417",
                "area": "Level 1",
                "notes": "",
            },
        )
        walk_pk = self.sql("SELECT id FROM safety_walks")[0][0]
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "add_finding",
                "finding_id": "F-2417-A",
                "location": "Stairwell2417",
                "description": "Guardrail gap2417",
                "priority": "fix this week2417",
                "owner": "Omar2417",
                "action_agreed": "Refit rail2417",
                "due_date": "2027-01-08",
            },
        )
        a_pk = self.sql("SELECT id FROM safety_findings")[0][0]
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{a_pk}",
            {
                "form": "close",
                "closed_by": "Manager2417",
                "closed_date": "2027-01-09",
                "evidence": "Rail refitted2417",
            },
        )
        body = self.get_ok("/safety-walk")
        self.assertIn("open findings: 0", body)
        self.assertIn("closed: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertNotIn("F-2417-A", self.get_ok("/"))

        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{a_pk}",
            {
                "form": "reopen",
                "reason": "Rail loose again2417",
                "actor": "Manager2417",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/safety-walk")
        self.assertIn("open findings: 1", body)
        self.assertIn("closed: 0", body)
        self.assertIn("overdue: 1", body)
        detail = self.get_ok(f"/safety-walk/{walk_pk}")
        self.assertIn("3 days overdue", detail)
        self.assertIn("was closed 2027-01-09", detail)
        self.assertIn("Rail refitted2417", detail)
        self.assertIn("Rail loose again2417", detail)
        today = self.get_ok("/")
        self.assertIn("F-2417-A", today)
        self.assertIn("Omar2417", today)

        rows = list(csv.reader(io.StringIO(self.get_ok("/safety-walk.csv"))))
        self.assertEqual(len(rows), 2)  # header + 1 finding
        flat = " ".join(rows[1])
        self.assertIn("F-2417-A", flat)
        self.assertIn("open", flat)
        self.assertIn("was closed 2027-01-09", flat)
        self.assertIn("Rail refitted2417", flat)
        self.assertIn("Rail loose again2417", flat)

        # Closing again with evidence clears Today; history stays.
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{a_pk}",
            {
                "form": "close",
                "closed_by": "Manager2417",
                "closed_date": "2027-01-11",
                "evidence": "Rail refitted and torqued2417",
            },
        )
        self.assertNotIn("F-2417-A", self.get_ok("/"))
        detail = self.get_ok(f"/safety-walk/{walk_pk}")
        self.assertIn("Rail loose again2417", detail)


if __name__ == "__main__":
    unittest.main()
