"""PPE correction and withdraw/restore history stays named.

Hand calculation first (today 2027-01-11):
- PPE-19000 hard hat issued 2027-01-04, interval 30
  -> due 2027-02-03, live 1.
- Correct 30 -> 60 (Mona19000, reason-one19000) -> due
  2027-03-05; correct 60 -> 45 (Layla19000, reason-two19000)
  -> due 2027-02-18. Both steps named on detail and CSV.
- Withdraw 2027-01-10 entered-twice19000 -> live 0; restore
  2027-01-11 sheet-confirmed19000 -> live 1, both named.
- Withdraw again wrong-worker19000 -> live 0, all named.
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


class PpeHistoryWd19000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site19000",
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
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,1)",
            ("W19000-1", "Ana19000"),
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_correction_and_withdraw_history_named(self) -> None:
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-19000",
                "employee_id": "W19000-1",
                "item": "Hard hat",
                "specification": "Type I, size M",
                "issued_date": "2027-01-04",
                "issued_by": "Store19000",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        pk = int(self.sql("SELECT id FROM ppe_issues")[0][0])
        self.assertIn("Live issues: 1", self.get_ok("/ppe"))
        self.assertIn("2027-02-03", self.get_ok(f"/ppe/{pk}"))

        for value, actor, reason, due in (
            ("60", "Mona19000", "reason-one19000", "2027-03-05"),
            ("45", "Layla19000", "reason-two19000", "2027-02-18"),
        ):
            self.post_ok(
                f"/ppe/{pk}",
                {
                    "form": "correct",
                    "replacement_interval_days": value,
                    "reason": reason,
                    "actor": actor,
                    "event_date": "2027-01-11",
                },
            )
            self.assertIn(due, self.get_ok(f"/ppe/{pk}"))

        detail = self.get_ok(f"/ppe/{pk}")
        for needle in (
            "30 -&gt; 60",
            "60 -&gt; 45",
            "reason-one19000",
            "reason-two19000",
            "Mona19000",
            "Layla19000",
        ):
            self.assertIn(needle, detail)
        rows = list(csv.reader(io.StringIO(self.get_ok("/ppe.csv"))))
        self.assertEqual(len(rows), 2)
        joined = ",".join(rows[1])
        for needle in ("reason-one19000", "reason-two19000", "2027-02-18"):
            self.assertIn(needle, joined)

        self.post_ok(
            f"/ppe/{pk}",
            {
                "form": "withdraw",
                "reason": "entered-twice19000",
                "actor": "Mona19000",
                "event_date": "2027-01-10",
            },
        )
        self.assertIn("Live issues: 0", self.get_ok("/ppe"))
        self.post_ok(
            f"/ppe/{pk}",
            {
                "form": "restore",
                "reason": "sheet-confirmed19000",
                "actor": "Omar19000",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live issues: 1", self.get_ok("/ppe"))
        detail = self.get_ok(f"/ppe/{pk}")
        for needle in (
            "entered-twice19000",
            "sheet-confirmed19000",
            "Omar19000",
            "reason-one19000",
        ):
            self.assertIn(needle, detail)

        self.post_ok(
            f"/ppe/{pk}",
            {
                "form": "withdraw",
                "reason": "wrong-worker19000",
                "actor": "Layla19000",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live issues: 0", self.get_ok("/ppe"))
        detail = self.get_ok(f"/ppe/{pk}")
        rows = list(csv.reader(io.StringIO(self.get_ok("/ppe.csv"))))
        joined = ",".join(rows[1])
        for needle in (
            "entered-twice19000",
            "sheet-confirmed19000",
            "wrong-worker19000",
        ):
            self.assertIn(needle, detail)
            self.assertIn(needle, joined)
        # History order in the CSV correction_note (the detail
        # page also names the standing withdraw reason up top).
        self.assertLess(
            joined.index("entered-twice19000"),
            joined.index("sheet-confirmed19000"),
        )
        self.assertLess(
            joined.index("sheet-confirmed19000"),
            joined.index("wrong-worker19000"),
        )


if __name__ == "__main__":
    unittest.main()
