"""PPE issue restored after its company ended (watchdog0816d6).

Hand calculation first (today 2027-01-11): site Alpha0816
opened 2026-12-01; company Sub0816, worker W0816-A Mona0816
hired 2026-12-01. PPE-A0816 hard hat issued 2027-01-09,
interval 30 days as entered -> replacement due 2027-02-08;
live PPE issues = 1. Withdrawn (entered twice0816, Dana0816,
2027-01-10); live = 0. Sub0816 ends 2027-01-08, after the
hire and before the withdrawn issue date, with no hours,
training, incident or permit records, so the end stands.
Restoring PPE-A0816 is refused naming Sub0816 and 2027-01-08;
it stays withdrawn, live stays 0. Control: company SubB0816,
worker W0816-B Omar0816 hired 2026-12-01, PPE-B0816 hard hat
issued 2027-01-07, interval 30 -> due 2027-02-06; withdrawn,
SubB0816 ends 2027-01-08, restore stands because the issue
predates the end: live issues for W0816-B = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeRestoreCompanyEndedWatchdog0816d6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0816",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        for name in ("Sub0816", "SubB0816"):
            self.post_ok(
                "/companies",
                {
                    "name": name,
                    "kind": "subcontractor",
                    "contact": "",
                    "scope": "steel0816",
                },
            )
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id, full_name, site_id, "
            "hire_date, company_id) VALUES(?,?,1,'2026-12-01',"
            "(SELECT id FROM companies WHERE name=?))",
            [("W0816-A", "Mona0816", "Sub0816"), ("W0816-B", "Omar0816", "SubB0816")],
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

    def issue(self, issue_id: str, employee_id: str, issued: str) -> int:
        self.post_ok(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": employee_id,
                "item": "Hard hat",
                "specification": "Type I0816",
                "issued_date": issued,
                "issued_by": "Store0816",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id='" + issue_id + "'")[0][
                0
            ]
        )

    def live(self, employee_id: str) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM ppe_issues WHERE employee_id='"
            + employee_id
            + "' AND withdrawn=0 AND replaced_by_id IS NULL "
            "AND returned_date=''"
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/ppe/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0816",
                "actor": "Dana0816",
                "event_date": "2027-01-10",
            },
        )

    def end_company(self, name: str) -> None:
        cid = self.sql("SELECT id FROM companies WHERE name='" + name + "'")[0][0]
        self.post_ok(
            f"/companies/{cid}/end",
            {"ended_date": "2027-01-08", "reason": "engagement finished0816"},
        )
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=" + str(cid)),
            [("2027-01-08",)],
        )

    def restore(self, pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed0816",
                "actor": "Dana0816",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_restore_after_company_end_refused_before_end_stands(self) -> None:
        pk = self.issue("PPE-A0816", "W0816-A", "2027-01-09")
        self.assertEqual(self.live("W0816-A"), [(1,)])
        self.withdraw(pk)
        self.assertEqual(self.live("W0816-A"), [(0,)])
        self.end_company("Sub0816")
        status, body = self.restore(pk)
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Sub0816", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live("W0816-A"), [(0,)])

        pk = self.issue("PPE-B0816", "W0816-B", "2027-01-07")
        self.withdraw(pk)
        self.end_company("SubB0816")
        status, body = self.restore(pk)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live("W0816-B"), [(1,)])


if __name__ == "__main__":
    unittest.main()
