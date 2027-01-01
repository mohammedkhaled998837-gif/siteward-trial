"""PPE replacement due today stays named on Today.

Hand first (today 2027-01-11):
- PPE-2429 hard hat, Sara2429, issued 2027-01-04, interval 7
  -> due 2027-01-11: due today, not overdue, named on Today.
- PPE-2430 gloves, Omar2429, issued 2027-01-05, interval 7
  -> due 2027-01-12: tomorrow, absent from Today.
- PPE-2431 boots, Lina2429, issued 2027-01-03, interval 7
  -> due 2027-01-10: overdue 1 day, overdue card only.
Replacing PPE-2429 on 2027-01-11 (interval 7, due 2027-01-18)
clears only it; reopening the app keeps the card standing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeDueTodayWd2429Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/ppe")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name) VALUES(?,?)",
            [
                ("E2429-A", "Sara2429"),
                ("E2429-B", "Omar2429"),
                ("E2429-C", "Lina2429"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def issue(self, issue_id: str, employee: str, item: str, issued: str) -> None:
        self.post_ok(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": employee,
                "item": item,
                "specification": "Size M",
                "issued_date": issued,
                "issued_by": "Store2429",
                "replacement_interval_days": "7",
                "notes": "",
            },
        )

    def test_due_today_named_until_replaced(self) -> None:
        self.issue("PPE-2429", "E2429-A", "Hard hat", "2027-01-04")
        self.issue("PPE-2430", "E2429-B", "Gloves", "2027-01-05")
        self.issue("PPE-2431", "E2429-C", "Boots", "2027-01-03")

        today = self.get_ok("/")
        self.assertIn("PPE replacements due today", today)
        self.assertIn("PPE-2429", today)
        self.assertIn("Sara2429", today)
        self.assertIn("due today", today)
        self.assertNotIn("PPE-2430", today)
        self.assertIn("PPE replacements overdue", today)
        self.assertIn("PPE-2431", today)
        self.assertIn("1 day overdue", today)

        # Reopening the app keeps the standing due-today line.
        fresh = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("PPE-2429", self.get_ok("/", fresh))

        pk = int(self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-2429'")[0][0])
        self.post_ok(
            f"/ppe/{pk}",
            {
                "form": "replace",
                "new_issue_id": "PPE-2432",
                "specification": "Size M",
                "issued_date": "2027-01-11",
                "issued_by": "Store2429",
                "replacement_interval_days": "7",
                "reason": "Due today, swapped at store",
            },
        )
        today = self.get_ok("/")
        self.assertNotIn("PPE-2429", today)
        self.assertIn("PPE-2431", today)


if __name__ == "__main__":
    unittest.main()
