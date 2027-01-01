"""Toolbox talk restored after its worker's company ended refused.

Hand numbers first (today 2027-01-11): site Alpha1540S14 opened
2026-12-01; company Sub1540S14, worker W1540S14 Mona1540S14 hired
2026-12-01. Talk 2027-01-09, Mona present: present 1, missing 0.
Withdraw the talk, end Sub1540S14 on 2027-01-08 (a withdrawn talk
does not block the ending). Restoring the talk is refused naming
Mona, Sub1540S14 and 2027-01-08; the talk stays withdrawn and
standing present stays 0, because recording that talk on
2027-01-09 would exclude Mona from the expected roster. Reopen
the company and the same restore stands: present 1, missing 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxRestoreCompanyEnded1540s14Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1540S14",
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
                "name": "Sub1540S14",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel1540s14",
            },
        )
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type,company\n"
            b"W1540S14,Mona1540S14,Operator,Alpha1540S14,2026-12-01,"
            b"subcontractor,Sub1540S14\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.cid = self.sql("SELECT id FROM companies WHERE name='Sub1540S14'")[0][0]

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
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-09",
                "topic": "Falls1540S14",
                "presenter": "Lead1540S14",
                "notes": "",
                "attendee_1": "1",
            },
        )
        present = (
            "SELECT COUNT(*) FROM toolbox_attendance a "
            "JOIN toolbox_talks t ON t.id=a.talk_id "
            "WHERE t.withdrawn=0 AND a.present=1"
        )
        self.assertEqual(self.sql(present), [(1,)])
        self.post_ok("/toolbox/1/withdraw", {"reason": "wrong sheet1540s14"})
        self.assertEqual(self.sql(present), [(0,)])
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-08", "reason": "done1540s14"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        status, _h, body = self.c.post(
            "/toolbox/1/restore", {"reason": "sheet found1540s14"}
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("Mona1540S14", body)
        self.assertIn("Sub1540S14", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM toolbox_talks WHERE id=1"), [(1,)]
        )
        self.assertEqual(self.sql(present), [(0,)])

        self.post_ok(f"/companies/{self.cid}/reopen", {"reason": "ending wrong1540s14"})
        status, _h, body = self.c.post(
            "/toolbox/1/restore", {"reason": "sheet found1540s14"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql(present), [(1,)])


if __name__ == "__main__":
    unittest.main()
