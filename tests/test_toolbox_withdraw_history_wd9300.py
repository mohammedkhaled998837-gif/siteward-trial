"""Toolbox talk withdraw/restore history is kept, not erased.

Hand calculation first (today 2027-01-11): roster Sara9300,
Omar9300, Mona9300, Lina9300 (4 expected). Talk 2027-01-08
"Fall protection9300" by Nadia9300, Sara and Omar present:
present 2 of 4 = 50.00%, missing 2. Withdraw ("entered
twice9300") then restore ("sheet confirmed9300"): present
stays 2 of 4, and both reasons stay named on the detail
screen and in the attendance CSV correction column. A second
withdraw ("wrong site9300") leaves all three events named.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxWithdrawHistoryWd9300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha9300','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,"
            "hire_date) VALUES(?,?,?,?,?)",
            [
                (1, "S9300", "Sara9300", 1, "2026-06-01"),
                (2, "O9300", "Omar9300", 1, "2026-06-01"),
                (3, "M9300", "Mona9300", 1, "2026-06-01"),
                (4, "L9300", "Lina9300", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_withdraw_and_restore_stay_named(self) -> None:
        self.post_ok(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-08",
                "topic": "Fall protection9300",
                "presenter": "Nadia9300",
                "notes": "Harness check9300",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        detail = self.get_ok("/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", detail)
        self.assertIn("Missing 2", detail)

        self.post_ok("/toolbox/1/withdraw", {"reason": "entered twice9300"})
        detail = self.get_ok("/toolbox/1")
        self.assertIn("Withdrawn", detail)
        self.assertIn("entered twice9300", detail)

        self.post_ok("/toolbox/1/restore", {"reason": "sheet confirmed9300"})
        detail = self.get_ok("/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", detail)
        self.assertIn("Missing 2", detail)
        self.assertIn("entered twice9300", detail)
        self.assertIn("sheet confirmed9300", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/toolbox/1.csv"))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [r["attendance"] for r in rows],
            ["missing", "missing", "present", "present"],
        )
        for row in rows:
            self.assertIn("entered twice9300", row["correction"])
            self.assertIn("sheet confirmed9300", row["correction"])

        self.post_ok("/toolbox/1/withdraw", {"reason": "wrong site9300"})
        detail = self.get_ok("/toolbox/1")
        self.assertIn("Withdrawn", detail)
        for text in (
            "entered twice9300",
            "sheet confirmed9300",
            "wrong site9300",
        ):
            self.assertIn(text, detail)


if __name__ == "__main__":
    unittest.main()
