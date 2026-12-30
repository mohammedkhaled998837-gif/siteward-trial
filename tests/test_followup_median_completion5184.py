"""Median completion days per live done incident follow-up.

Hand calculation first: incident dated 2027-01-01.
- Done 2027-01-10: 9 days. Done 2027-01-03: 2 days.
  Done 2027-01-06: 5 days. Sorted 2/5/9, median 5 days.
- An open item and a withdrawn done item (2027-01-31, 30 days)
  are outside the median and must not move it.
- Adding a live done item at 2027-01-13 (12 days) makes
  2/5/9/12, median (5+9)/2 = 7 days.
- No live done item: undefined on screen, header-only CSV
  carrying median_completion_days as the last column.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal

from siteward.pages.incident_followups_common import (
    completion_days,
    median_completion_days,
    median_completion_text,
)
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupMedianCompletion5184Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 1)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Median Site5184",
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
            ("Worker5184", 1, "2027-01-01", "Fell5184", "C-5184"),
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def create_done(self, fid: str, done_date: str) -> None:
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": fid,
                "incident_id": "1",
                "item": f"Item {fid}",
                "owner": "Owner5184",
                "due_date": "2027-02-15",
                "status": "done",
                "done_date": done_date,
                "done_by": "Owner5184",
                "evidence_note": f"Evidence {fid}",
                "notes": "",
            },
        )

    def csv_rows(self) -> list[list[str]]:
        return list(csv.reader(io.StringIO(self.get_ok("/incident-followups.csv"))))

    def test_median_completion_days(self) -> None:
        self.assertIsNone(median_completion_days([]))
        self.assertEqual(median_completion_days([7]), Decimal(7))
        self.assertEqual(median_completion_days([2, 9, 4]), Decimal(4))
        self.assertEqual(median_completion_days([3, 4]), Decimal("3.5"))
        self.assertEqual(median_completion_text(None), "")
        self.assertEqual(completion_days([]), [])

        body = self.get_ok("/incident-followups")
        self.assertIn("median completion: undefined", body)
        rows = self.csv_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-1], "median_completion_days")

        self.create_done("FU5184-A", "2027-01-10")
        self.create_done("FU5184-B", "2027-01-03")
        self.create_done("FU5184-C", "2027-01-06")
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": "FU5184-OPEN",
                "incident_id": "1",
                "item": "Open item5184",
                "owner": "Owner5184",
                "due_date": "2027-02-15",
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
        )
        self.create_done("FU5184-WD", "2027-01-31")
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM incident_followups WHERE followup_id='FU5184-WD'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/incident-followups/{pk}",
            {
                "form": "withdraw",
                "reason": "Covered elsewhere5184",
                "actor": "Owner5184",
                "event_date": "2027-02-01",
            },
        )

        body = self.get_ok("/incident-followups")
        self.assertIn("median completion: 5 days across 3 live done items", body)
        rows = self.csv_rows()
        self.assertEqual(rows[0][-1], "median_completion_days")
        self.assertEqual([row[-1] for row in rows[1:]], ["5"] * 5)

        self.create_done("FU5184-D", "2027-01-13")
        body = self.get_ok("/incident-followups")
        self.assertIn("median completion: 7 days across 4 live done items", body)
        rows = self.csv_rows()
        self.assertEqual([row[-1] for row in rows[1:]], ["7"] * 6)


if __name__ == "__main__":
    unittest.main()
