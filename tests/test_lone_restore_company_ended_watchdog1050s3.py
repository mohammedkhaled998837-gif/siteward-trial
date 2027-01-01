"""Lone shift restored after company ended (watchdog1050s3).

Hand calculation first (today 2027-01-11): site Alpha1050S3 opened
2026-12-01; company Sub1050S3, worker W1050S3 Mona1050S3 hired
2026-12-01. Lone shift 2027-01-10 08:00-12:00 every 60 minutes
(live 1, slots 09:00/10:00/11:00/12:00 = 4). Withdraw it
(withdrawn 1, live 0); ending Sub1050S3 on 2027-01-08 stands.
Restoring the shift is refused naming Mona1050S3, Sub1050S3 and
2027-01-08; withdrawn stays 1. Control: reopen the company and
the restore stands, withdrawn 0, live 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneRestoreCompanyEndedWatchdog1050s3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S3",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/companies",
            {
                "name": "Sub1050S3",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel1050s3",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name, site_id, "
            "hire_date, company_id) VALUES('W1050S3','Mona1050S3',1,"
            "'2026-12-01',(SELECT id FROM companies "
            "WHERE name='Sub1050S3'))"
        )
        conn.commit()
        conn.close()
        self.cid = self.sql("SELECT id FROM companies WHERE name='Sub1050S3'")[0][0]
        self.worker_id = self.sql("SELECT id FROM workers WHERE employee_id='W1050S3'")[
            0
        ][0]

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

    def test_restore_after_company_ended_refused(self) -> None:
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": str(self.worker_id),
                "site_id": "1",
                "work_date": "2027-01-10",
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadia1050S3",
                "location": "North gate1050s3",
                "task": "Gate watch1050s3",
            },
        )
        shift_id = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lone_worker_shifts WHERE withdrawn=0"),
            [(1,)],
        )
        self.post_ok(
            f"/lone-workers/{shift_id}/withdraw", {"reason": "entered twice1050s3"}
        )
        self.assertEqual(self.sql("SELECT withdrawn FROM lone_worker_shifts"), [(1,)])
        self.post_ok(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-08", "reason": "scope complete1050s3"},
        )
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("2027-01-08",)],
        )
        body = self.post_ok(
            f"/lone-workers/{shift_id}/restore", {"reason": "sheet was right1050s3"}
        )
        self.assertIn("Mona1050S3", body)
        self.assertIn("Sub1050S3", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.sql("SELECT withdrawn FROM lone_worker_shifts"), [(1,)])
        # Control: reopen the engagement and the restore stands.
        self.post_ok(
            f"/companies/{self.cid}/reopen", {"reason": "engagement extended1050s3"}
        )
        self.post_ok(
            f"/lone-workers/{shift_id}/restore", {"reason": "sheet was right1050s3"}
        )
        self.assertEqual(self.sql("SELECT withdrawn FROM lone_worker_shifts"), [(0,)])


if __name__ == "__main__":
    unittest.main()
