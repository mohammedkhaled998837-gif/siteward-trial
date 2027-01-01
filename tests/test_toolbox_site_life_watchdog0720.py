"""Toolbox talk restored outside site life refused by name.

Hand calculation first (today 2027-01-11): Alpha0720 opened
2026-12-01, roster 2 (Sara0720, Omar0720). Talk 2027-01-09
"Ladders0720" with Sara present: present 1 of 2, missing 1.
Withdrawn and restored while the site is open it stands again
(live talks 1). Withdrawn again, then Alpha0720 closes
2027-01-08: restoring the 2027-01-09 talk is refused naming
Alpha0720 and 2027-01-08, it stays withdrawn, live talks stay 0
and its 2 attendance rows stand (1 present, 1 missing).
Recording a new talk dated 2027-01-09 at the closed site is
likewise refused naming Alpha0720 and 2027-01-08; total talks
stay 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxSiteLifeWatchdog0720Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0720",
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
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "S0720", "Sara0720", 1, "2026-06-01"),
                (2, "O0720", "Omar0720", 1, "2026-06-01"),
            ],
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

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "400")), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def test_restore_outside_site_life_refused(self) -> None:
        self.post_ok(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-09",
                "topic": "Ladders0720",
                "presenter": "Nadia0720",
                "notes": "",
                "attendee_1": "1",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*), SUM(present) FROM toolbox_attendance WHERE talk_id=1"
            ),
            [(2, 1)],
        )
        self.post_ok("/toolbox/1/withdraw", {"reason": "entered twice0720"})
        self.post_ok("/toolbox/1/restore", {"reason": "sheet confirmed0720"})
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM toolbox_talks WHERE withdrawn=0"),
            [(1,)],
        )
        self.post_ok("/toolbox/1/withdraw", {"reason": "wrong sheet0720"})
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0720"},
        )
        self.refused(
            "/toolbox/1/restore",
            {"reason": "sheet confirmed0720"},
            "Alpha0720",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM toolbox_talks WHERE withdrawn=0"),
            [(0,)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*), SUM(present) FROM toolbox_attendance WHERE talk_id=1"
            ),
            [(2, 1)],
        )
        self.refused(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-09",
                "topic": "Scaffolds0720",
                "presenter": "Nadia0720",
                "notes": "",
            },
            "Alpha0720",
            "2027-01-08",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_talks"), [(1,)])


if __name__ == "__main__":
    unittest.main()
