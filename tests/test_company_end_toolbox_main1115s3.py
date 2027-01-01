"""A company cannot end before a toolbox talk its worker attended.

Hand calculation first (today 2027-01-11): site Alpha1115S3 opened
2026-12-01; company Sub1115S3, worker W1115S3 Mona1115S3 hired
2026-12-01. A talk on 2027-01-07 with Mona present is withdrawn, so
it does not block. A standing talk on 2027-01-09 with Mona present:
attendance rows 1, present 1, missing 0. Ending Sub1115S3 on
2027-01-08 is refused naming 1 toolbox attendance record(s) latest
2027-01-09; ended_date stays empty and present stays 1. Ending on
2027-01-09, the talk date itself, stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyEndToolboxMain1115S3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1115S3",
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
        self.post_ok(
            "/companies",
            {
                "name": "Sub1115S3",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel1115s3",
            },
        )
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type,company\n"
            b"W1115S3,Mona1115S3,Operator,Alpha1115S3,2026-12-01,"
            b"subcontractor,Sub1115S3\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(1,)])
        self.cid = self.sql("SELECT id FROM companies WHERE name='Sub1115S3'")[0][0]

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

    def talk(self, when: str, topic: str) -> None:
        self.post_ok(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": when,
                "topic": topic,
                "presenter": "Lead1115S3",
                "notes": "",
                "attendee_1": "1",
            },
        )

    def test_end_before_standing_toolbox_attendance_refused(self) -> None:
        self.talk("2027-01-07", "Ladders1115S3")
        self.post_ok("/toolbox/1/withdraw", {"reason": "wrong sheet1115s3"})
        self.talk("2027-01-09", "Falls1115S3")
        present = (
            "SELECT COUNT(*) FROM toolbox_attendance a "
            "JOIN toolbox_talks t ON t.id=a.talk_id "
            "WHERE t.withdrawn=0 AND a.present=1"
        )
        self.assertEqual(self.sql(present), [(1,)])

        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-08", "reason": "done1115s3"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("1 toolbox attendance record(s) (latest 2027-01-09)", body)
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("",)],
        )
        self.assertEqual(self.sql(present), [(1,)])

        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-09", "reason": "done1115s3"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("2027-01-09",)],
        )
        self.assertEqual(self.sql(present), [(1,)])


if __name__ == "__main__":
    unittest.main()
