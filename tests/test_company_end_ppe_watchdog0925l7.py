"""Company ended before a standing PPE issue (watchdog0925l7).

Hand calculation first (today 2027-01-11): site Alpha0925L7
opened 2026-12-01; company Sub0925L7, worker W0925L7
Mona0925L7 hired 2026-12-01. PPE-0925L7 hard hat issued
2027-01-09, interval 30 days as entered -> replacement due
2027-02-08; live PPE issues = 1. Ending Sub0925L7 on
2027-01-08 is refused naming 1 PPE issue(s) latest
2027-01-09; ended_date stays empty, live stays 1. Control:
ending on 2027-01-09, the issue date itself, stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyEndPpeWatchdog0925l7Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0925L7",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/companies",
            {
                "name": "Sub0925L7",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel0925l7",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name, site_id, "
            "hire_date, company_id) VALUES('W0925L7','Mona0925L7',1,"
            "'2026-12-01',(SELECT id FROM companies "
            "WHERE name='Sub0925L7'))"
        )
        conn.commit()
        conn.close()
        self.cid = self.sql("SELECT id FROM companies WHERE name='Sub0925L7'")[0][0]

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

    def test_end_before_standing_ppe_refused_on_issue_date_stands(self) -> None:
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-0925L7",
                "employee_id": "W0925L7",
                "item": "Hard hat",
                "specification": "Type I0925L7",
                "issued_date": "2027-01-09",
                "issued_by": "Store0925L7",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        live = "SELECT COUNT(*) FROM ppe_issues WHERE withdrawn=0"
        self.assertEqual(self.sql(live), [(1,)])
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-08", "reason": "done0925l7"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("1 PPE issue(s) (latest 2027-01-09)", body)
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("",)],
        )
        self.assertEqual(self.sql(live), [(1,)])
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-09", "reason": "done0925l7"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("2027-01-09",)],
        )
        self.assertEqual(self.sql(live), [(1,)])


if __name__ == "__main__":
    unittest.main()
