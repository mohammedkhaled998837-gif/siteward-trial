"""Withdrawing a PPE replacement restores the original (watchdog0945p5).

Hand calculation first (today pinned 2027-01-11): site Alpha0945P5
opened 2026-12-01; worker W0945P5 Mona0945P5 hired 2026-12-01.
PPE-A0945P5 hard hat issued 2026-12-12, interval 30 days as entered
-> replacement due 2027-01-11 (due today); live issues = 1.
Replaced 2027-01-10 by PPE-B0945P5, interval 30 -> due 2027-02-09;
live = 1 (B), A replaced. Withdrawing B on 2027-01-11 (entered
twice0945P5) means that replacement never stood, so A stands live
again: live = 1 (A, due 2027-01-11), replaced = 0, withdrawn = 1,
and restoring B then refuses naming A, live staying 1. Control:
W0945P5-B Omar0945P5, PPE-C0945P5 issued 2027-01-05 interval 30 ->
due 2027-02-04, replaced 2027-01-09 by PPE-D0945P5, D returned
2027-01-10: a return is a real handing-back, so C stays replaced
and live = 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeReplaceWithdrawWatchdog0945p5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0945P5",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id, full_name, site_id, "
            "hire_date) VALUES(?,?,1,'2026-12-01')",
            [("W0945P5", "Mona0945P5"), ("W0945P5-B", "Omar0945P5")],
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
                "specification": "Type I0945P5",
                "issued_date": issued,
                "issued_by": "Store0945P5",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        return self.pk(issue_id)

    def pk(self, issue_id: str) -> int:
        return int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id='" + issue_id + "'")[0][
                0
            ]
        )

    def replace(self, pk: int, new_id: str, issued: str) -> int:
        self.post_ok(
            f"/ppe/{pk}",
            {
                "form": "replace",
                "new_issue_id": new_id,
                "specification": "Type I0945P5",
                "issued_date": issued,
                "issued_by": "Store0945P5",
                "replacement_interval_days": "30",
                "reason": "worn0945P5",
            },
        )
        return self.pk(new_id)

    def counts(self, employee_id: str) -> tuple[int, int, int]:
        rows = self.sql(
            "SELECT "
            "SUM(withdrawn=0 AND replaced_by_id IS NULL "
            "AND returned_date=''), "
            "SUM(withdrawn=0 AND replaced_by_id IS NOT NULL), "
            "SUM(withdrawn=1) FROM ppe_issues "
            "WHERE employee_id='" + employee_id + "'"
        )
        return (int(rows[0][0]), int(rows[0][1]), int(rows[0][2]))

    def test_withdraw_replacement_restores_original(self) -> None:
        a_pk = self.issue("PPE-A0945P5", "W0945P5", "2026-12-12")
        self.assertEqual(self.counts("W0945P5"), (1, 0, 0))
        b_pk = self.replace(a_pk, "PPE-B0945P5", "2027-01-10")
        self.assertEqual(self.counts("W0945P5"), (1, 1, 0))

        self.post_ok(
            f"/ppe/{b_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0945P5",
                "actor": "Dana0945P5",
                "event_date": "2027-01-11",
            },
        )
        # A stands live again, due today; B withdrawn; none replaced.
        self.assertEqual(self.counts("W0945P5"), (1, 0, 1))
        self.assertEqual(
            self.sql(
                "SELECT issue_id FROM ppe_issues WHERE employee_id="
                "'W0945P5' AND withdrawn=0 AND replaced_by_id IS NULL "
                "AND returned_date=''"
            ),
            [("PPE-A0945P5",)],
        )
        status, _h, body = self.c.request("GET", f"/ppe/{a_pk}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-01-11", body)
        self.assertIn("PPE-B0945P5", body)

        # Restoring the withdrawn replacement now refuses naming A.
        _status, _h, body = self.c.post(
            f"/ppe/{b_pk}",
            {
                "form": "restore",
                "reason": "record confirmed0945P5",
                "actor": "Dana0945P5",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("PPE-A0945P5", body)
        self.assertEqual(self.counts("W0945P5"), (1, 0, 1))

    def test_return_replacement_keeps_original_replaced(self) -> None:
        c_pk = self.issue("PPE-C0945P5", "W0945P5-B", "2027-01-05")
        d_pk = self.replace(c_pk, "PPE-D0945P5", "2027-01-09")
        self.post_ok(
            f"/ppe/{d_pk}",
            {
                "form": "return",
                "returned_date": "2027-01-10",
                "reason": "left site0945P5",
                "actor": "Dana0945P5",
            },
        )
        self.assertEqual(self.counts("W0945P5-B"), (0, 1, 0))
