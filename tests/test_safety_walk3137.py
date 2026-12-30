"""Management safety walk findings/actions.

Hand calculation first (today 2027-01-11):
- Walk SW-3137 on 2027-01-08 with 3 findings: A due 2027-01-09
  open -> 2 days overdue; B due 2027-01-15 open; C due 2027-01-10
  closed 2027-01-10. Open 2, closed 1, overdue 1, share 33.33%.
- Close A -> open 1, closed 2, overdue 0, share 66.67%.
  Reopen A -> open 2, closed 1, overdue 1.
- Withdraw B -> findings 2, open 1; restore -> 3, open 2.
- Export header + 3 finding rows.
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


class SafetyWalk3137Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site3137",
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

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def walk(self, **over: str) -> dict[str, str]:
        fields = {
            "walk_id": "SW-3137",
            "site_id": "1",
            "walk_date": "2027-01-08",
            "walked_by": "Manager3137",
            "area": "Levels 1-2",
            "notes": "",
        }
        fields.update(over)
        return fields

    def finding(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "add_finding",
            "finding_id": "F-3137-A",
            "location": "Stairwell3137",
            "description": "Guardrail gap3137",
            "priority": "fix this week3137",
            "owner": "Foreman3137",
            "action_agreed": "Refit rail3137",
            "due_date": "2027-01-09",
        }
        fields.update(over)
        return fields

    def test_walk_findings_close_and_export(self) -> None:
        self.post_refused("/safety-walk", self.walk(walked_by=""), "walked_by")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM safety_walks"), [(0,)])

        self.post_ok("/safety-walk", self.walk())
        walk_pk = self.sql("SELECT id FROM safety_walks")[0][0]
        self.post_refused(
            "/safety-walk", self.walk(walk_id="sw-3137"), "already recorded"
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM safety_walks"), [(1,)])
        # No findings yet: share undefined, never zero.
        self.assertIn("closed share: undefined", self.get_ok("/safety-walk"))

        self.post_ok(f"/safety-walk/{walk_pk}", self.finding())
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            self.finding(
                finding_id="F-3137-B",
                location="Exit route3137",
                description="Blocked exit3137",
                action_agreed="=SUM(A1)",
                due_date="2027-01-15",
            ),
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            self.finding(
                finding_id="F-3137-C",
                location="Walkway3137",
                description="Trailing cable3137",
                owner="Electrician3137",
                action_agreed="Reroute cable3137",
                due_date="2027-01-10",
            ),
        )
        # Duplicates, blanks and due-before-walk save nothing.
        self.post_refused(
            f"/safety-walk/{walk_pk}",
            self.finding(finding_id="f-3137-a", location="Elsewhere3137"),
            "already recorded",
        )
        self.post_refused(
            f"/safety-walk/{walk_pk}",
            self.finding(
                finding_id="F-3137-X",
                location="stairwell3137",
                description="guardrail gap3137",
            ),
            "already on this walk",
        )
        self.post_refused(
            f"/safety-walk/{walk_pk}",
            self.finding(finding_id="F-3137-Y", location="Yard3137", owner=""),
            "owner",
        )
        self.post_refused(
            f"/safety-walk/{walk_pk}",
            self.finding(
                finding_id="F-3137-Z", location="Yard3137", due_date="2027-01-07"
            ),
            "before the walk",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM safety_findings"), [(3,)])

        c_pk = self.sql("SELECT id FROM safety_findings WHERE finding_id='F-3137-C'")[
            0
        ][0]
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{c_pk}",
            {
                "form": "close",
                "closed_by": "Manager3137",
                "closed_date": "2027-01-10",
                "evidence": "Cable rerouted3137",
            },
        )
        body = self.get_ok("/safety-walk")
        self.assertIn("Live walks: 1", body)
        self.assertIn("open findings: 2", body)
        self.assertIn("closed: 1", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("closed share: 33.33%", body)
        detail = self.get_ok(f"/safety-walk/{walk_pk}")
        self.assertIn("2 days overdue", detail)
        self.assertIn("F-3137-A", detail)

        a_pk = self.sql("SELECT id FROM safety_findings WHERE finding_id='F-3137-A'")[
            0
        ][0]
        # Closing without evidence is refused; counts do not move.
        self.post_refused(
            f"/safety-walk/{walk_pk}/finding/{a_pk}",
            {
                "form": "close",
                "closed_by": "Manager3137",
                "closed_date": "2027-01-11",
                "evidence": "",
            },
            "evidence",
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{a_pk}",
            {
                "form": "close",
                "closed_by": "Manager3137",
                "closed_date": "2027-01-11",
                "evidence": "Rail refitted3137",
            },
        )
        body = self.get_ok("/safety-walk")
        self.assertIn("open findings: 1", body)
        self.assertIn("closed: 2", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("closed share: 66.67%", body)
        # Reopen with a reason: overdue again.
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{a_pk}",
            {
                "form": "reopen",
                "reason": "Rail loose again3137",
                "actor": "Manager3137",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/safety-walk")
        self.assertIn("open findings: 2", body)
        self.assertIn("overdue: 1", body)

        # Correct B's due date with a reason, old -> new kept.
        b_pk = self.sql("SELECT id FROM safety_findings WHERE finding_id='F-3137-B'")[
            0
        ][0]
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{b_pk}",
            {
                "form": "correct",
                "location": "Exit route3137",
                "description": "Blocked exit3137",
                "priority": "fix this week3137",
                "owner": "Foreman3137",
                "action_agreed": "=SUM(A1)",
                "due_date": "2027-01-20",
                "reason": "Materials late3137",
                "actor": "Manager3137",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn(
            "2027-01-15 -&gt; 2027-01-20", self.get_ok(f"/safety-walk/{walk_pk}")
        )
        # Withdraw / restore B.
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{b_pk}",
            {
                "form": "withdraw",
                "reason": "Duplicate of action3137",
                "actor": "Manager3137",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/safety-walk")
        self.assertIn("open findings: 1", body)
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{b_pk}",
            {
                "form": "restore",
                "reason": "Keep on walk3137",
                "actor": "Manager3137",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("open findings: 2", self.get_ok("/safety-walk"))

        # Withdrawn walk refuses new findings until restored.
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "withdraw",
                "reason": "Walk superseded3137",
                "actor": "Manager3137",
                "event_date": "2027-01-11",
            },
        )
        self.post_refused(
            f"/safety-walk/{walk_pk}",
            self.finding(finding_id="F-3137-W", location="Roof3137"),
            "withdrawn",
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "restore",
                "reason": "Walk stands3137",
                "actor": "Manager3137",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live walks: 1", self.get_ok("/safety-walk"))

        status, _h, body = self.c.request("GET", "/safety-walk.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)  # header + 3 findings
        flat = [cell for row in rows for cell in row]
        self.assertIn("Walk Site3137", flat)
        self.assertIn("2027-01-20", flat)
        self.assertIn("'=SUM(A1)", flat)
        self.assertIn("open", flat)
        self.assertIn("closed", flat)


if __name__ == "__main__":
    unittest.main()
