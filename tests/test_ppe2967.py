"""PPE issue/replacement register per worker.

Hand calculation first (today 2027-01-11):
- PPE-1 W2967-1 hard hat issued 2026-12-12, interval 30 days
  as entered -> due 2027-01-11, due today, not overdue.
- PPE-2 W2967-1 gloves issued 2026-12-01, interval 30 ->
  due 2026-12-31, overdue by 11 days.
- PPE-3 W2967-2 safety-toe boots issued 2027-01-04,
  interval 180 -> due 2027-07-03.
- Live 3, overdue replacements 1.
- Replace PPE-2 on 2027-01-11 as PPE-4 interval 30 ->
  due 2027-02-10; live still 3, overdue 0; re-replace refused.
- Return PPE-3 -> live 2. Withdraw PPE-1 -> live 1;
  restore -> live 2.
- Correct PPE-1 interval 30 -> 60 -> due 2027-02-10.
- Export header + 4 rows (PPE-1..PPE-4).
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


class Ppe2967Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2967",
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
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,1)",
            [("W2967-1", "Ana2967"), ("W2967-2", "Ben2967")],
        )
        conn.commit()
        conn.close()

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

    def add(self, **over: str) -> None:
        fields = {
            "issue_id": "PPE-1",
            "employee_id": "W2967-1",
            "item": "Hard hat",
            "specification": "Type I, size M",
            "issued_date": "2026-12-12",
            "issued_by": "Store2967",
            "replacement_interval_days": "30",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/ppe", fields)

    def pk(self, issue_id: str) -> int:
        return int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id=?", (issue_id,))[0][0]
        )

    def test_issue_overdue_replace_return_withdraw_export(self) -> None:
        self.add()
        self.add(
            issue_id="PPE-2",
            item="Gloves",
            specification="Cut-resistant, size L",
            issued_date="2026-12-01",
        )
        self.add(
            issue_id="PPE-3",
            employee_id="W2967-2",
            item="Safety-toe boots",
            specification="Size 43",
            issued_date="2027-01-04",
            replacement_interval_days="180",
        )
        body = self.get_ok("/ppe")
        self.assertIn("Live issues: 3", body)
        self.assertIn("overdue replacements: 1", body)
        self.assertIn("2027-01-11", body)  # PPE-1 due today
        self.assertIn("2026-12-31", body)  # PPE-2 due, passed
        self.assertIn("overdue by 11 days", body)
        self.assertIn("2027-07-03", body)  # PPE-3 due
        self.assertIn("Ana2967", body)

        # Refusals by name, nothing stored.
        for fields, needle in (
            ({"issue_id": "PPE-1", "item": "Ear plugs"}, "already recorded"),
            ({"issue_id": "PPE-9", "item": "hard hat"}, "already has"),
            ({"issue_id": "PPE-9", "employee_id": "NOPE"}, "not a recorded worker"),
            (
                {
                    "issue_id": "PPE-9",
                    "item": "Ear plugs",
                    "replacement_interval_days": "",
                },
                "replacement_interval_days",
            ),
            (
                {
                    "issue_id": "PPE-9",
                    "item": "Ear plugs",
                    "replacement_interval_days": "0",
                },
                "replacement_interval_days",
            ),
            (
                {
                    "issue_id": "PPE-9",
                    "item": "Ear plugs",
                    "replacement_interval_days": "monthly",
                },
                "replacement_interval_days",
            ),
            (
                {
                    "issue_id": "PPE-9",
                    "item": "Ear plugs",
                    "replacement_interval_days": "99999999999999999999",
                },
                "replacement_interval_days",
            ),
            ({"issue_id": "PPE-9", "item": ""}, "item is empty"),
        ):
            _status, _h, resp = self.c.post(
                "/ppe",
                {
                    "issue_id": "PPE-9",
                    "employee_id": "W2967-1",
                    "item": "Ear plugs",
                    "specification": "",
                    "issued_date": "2027-01-11",
                    "issued_by": "Store2967",
                    "replacement_interval_days": "30",
                    "notes": "",
                    **fields,
                },
            )
            self.assertIn(needle, resp, fields)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM ppe_issues"), [(3,)])

        # Replace the overdue gloves; live count does not double.
        self.post_ok(
            f"/ppe/{self.pk('PPE-2')}",
            {
                "form": "replace",
                "new_issue_id": "PPE-4",
                "specification": "Cut-resistant, size L",
                "issued_date": "2027-01-11",
                "issued_by": "Store2967",
                "replacement_interval_days": "30",
                "reason": "Worn through",
            },
        )
        body = self.get_ok("/ppe")
        self.assertIn("Live issues: 3", body)
        self.assertIn("overdue replacements: 0", body)
        self.assertIn("2027-02-10", body)
        self.assertIn("replaced", body)
        _status, _h, resp = self.c.post(
            f"/ppe/{self.pk('PPE-2')}",
            {
                "form": "replace",
                "new_issue_id": "PPE-5",
                "specification": "",
                "issued_date": "2027-01-11",
                "issued_by": "Store2967",
                "replacement_interval_days": "30",
                "reason": "Again",
            },
        )
        self.assertIn("already replaced", resp)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM ppe_issues"), [(4,)])

        # Return the boots, withdraw and restore the hard hat.
        self.post_ok(
            f"/ppe/{self.pk('PPE-3')}",
            {
                "form": "return",
                "returned_date": "2027-01-11",
                "reason": "Worker transferred",
                "actor": "Store2967",
            },
        )
        self.assertIn("Live issues: 2", self.get_ok("/ppe"))
        self.post_ok(
            f"/ppe/{self.pk('PPE-1')}",
            {
                "form": "withdraw",
                "reason": "Recorded in error",
                "actor": "Store2967",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live issues: 1", self.get_ok("/ppe"))
        self.post_ok(
            f"/ppe/{self.pk('PPE-1')}",
            {
                "form": "restore",
                "reason": "Record was right",
                "actor": "Store2967",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live issues: 2", self.get_ok("/ppe"))

        # Correct the interval with a reason; old -> new kept.
        self.post_ok(
            f"/ppe/{self.pk('PPE-1')}",
            {
                "form": "correct",
                "replacement_interval_days": "60",
                "reason": "Maker guidance for this model",
                "actor": "Store2967",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/ppe/{self.pk('PPE-1')}")
        self.assertIn("2027-02-10", detail)
        self.assertIn("30 -&gt; 60", detail)

        # Export: header + 4 rows, statuses and due dates.
        rows = list(csv.reader(io.StringIO(self.get_ok("/ppe.csv"))))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0][0], "issue_id")
        by_id = {r[0]: r for r in rows[1:]}
        self.assertIn("replaced", by_id["PPE-2"])
        self.assertIn("returned", by_id["PPE-3"])
        self.assertIn("2027-02-10", by_id["PPE-4"])


if __name__ == "__main__":
    unittest.main()
