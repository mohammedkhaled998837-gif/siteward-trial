"""Toolbox talk withdraw/restore stays in the record history.

Hand calculation first: today 2027-01-11, roster 4, talk 2027-01-08
"Fall protection8600" by Nadia8600 with Sara and Omar present:
present 2 of 4 = 50.00%, missing 2. Withdrawn for "entered
twice8600" and restored for "sheet confirmed8600", the talk stands
again with present 2 of 4 once, and the detail page and attendance
CSV still name both events with their reasons. A second withdrawal
"wrong sheet8600" leaves all three events named, talk withdrawn.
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


class ToolboxWithdrawHistoryWd8600Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha8600','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "S8600", "Sara8600", 1, "2026-06-01"),
                (2, "O8600", "Omar8600", 1, "2026-06-01"),
                (3, "M8600", "Mona8600", 1, "2026-06-01"),
                (4, "L8600", "Layla8600", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def get_ok(self, path):
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return body

    def test_withdraw_restore_history_named_detail_and_csv(self):
        status, headers, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-08",
                "topic": "Fall protection8600",
                "presenter": "Nadia8600",
                "notes": "",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(headers.get("Location"), "/toolbox/1")
        detail = self.get_ok("/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", detail)
        self.assertIn("Missing 2", detail)

        status, _h, body = self.c.post(
            "/toolbox/1/withdraw", {"reason": "entered twice8600"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        detail = self.get_ok("/toolbox/1")
        self.assertIn("Withdrawn — entered twice8600", detail)

        status, _h, body = self.c.post(
            "/toolbox/1/restore", {"reason": "sheet confirmed8600"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        detail = self.get_ok("/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", detail)
        self.assertIn("entered twice8600", detail)
        self.assertIn("sheet confirmed8600", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/toolbox/1.csv"))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            sorted(r["attendance"] for r in rows),
            ["missing", "missing", "present", "present"],
        )
        history = rows[0]["correction"]
        self.assertIn("entered twice8600", history)
        self.assertIn("sheet confirmed8600", history)

        status, _h, body = self.c.post(
            "/toolbox/1/withdraw", {"reason": "wrong sheet8600"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        detail = self.get_ok("/toolbox/1")
        self.assertIn("Withdrawn — wrong sheet8600", detail)
        for reason in ("entered twice8600", "sheet confirmed8600"):
            self.assertIn(reason, detail)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/toolbox/1.csv"))))
        for reason in (
            "entered twice8600",
            "sheet confirmed8600",
            "wrong sheet8600",
        ):
            self.assertIn(reason, rows[0]["correction"])


if __name__ == "__main__":
    unittest.main()
