"""Worker-edit choices are read as typed, never trimmed into shape.

Sex, day-to-day supervision and employment type are selects, but
the edit door stripped the typed value first: a whitespace control
character (VT/FF/NEL) around "M", "yes" or "employee" was trimmed
away and saved as a choice the manager never typed cleanly, and an
unknown supervision value was refused without naming what was
typed. The refusal names the field and the typed value or its
control-character code, saving nothing; blank sex/supervision and
clean choices save as before.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type,"
    "day_to_day_supervised\n"
    "W2597,Worker Person,Carpenter,Yard,2028-01-10,employee,no\n"
)

BASE = {
    "employee_id": "W2597",
    "full_name": "Worker Person",
    "job_title": "Carpenter",
    "site_id": "1",
    "hire_date": "2028-01-10",
    "employment_type": "employee",
    "date_of_birth": "1990-05-01",
    "sex": "F",
    "address": "1 Home St",
    "day_to_day_supervised": "no",
}


class WorkerEditChoiceTypedTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        self.assertIn("1 added", body, status)

    def tearDown(self):
        os.unlink(self.db)

    def worker(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT sex, day_to_day_supervised, employment_type FROM workers"
        ).fetchall()
        conn.close()
        return row

    def test_poisoned_and_unknown_choices_refused_by_name(self):
        before = self.worker()
        for over, named in (
            ({"sex": "\x0bM"}, ("sex", "U+000B")),
            ({"sex": "F\x85"}, ("sex", "U+0085")),
            ({"day_to_day_supervised": "\x0cyes"}, ("day_to_day_supervised", "U+000C")),
            ({"employment_type": "employee\x0b"}, ("employment_type", "U+000B")),
            ({"day_to_day_supervised": "banana"}, ("day_to_day_supervised", "banana")),
            ({"sex": "<script>2597"}, ("sex", "&lt;script&gt;2597")),
        ):
            status, _h, body = self.c.post("/workers/W2597", dict(BASE, **over))
            self.assertFalse(status.startswith(("303", "500")), (over, status))
            for text in named:
                self.assertIn(text, body, over)
            self.assertEqual(self.worker(), before, over)

    def test_clean_and_blank_choices_save(self):
        status, _h, body = self.c.post(
            "/workers/W2597",
            dict(BASE, sex="M", day_to_day_supervised="yes"),
        )
        self.assertTrue(status.startswith("303"), (status, body[:400]))
        self.assertEqual(self.worker(), [("M", "yes", "employee")])
        status, _h, body = self.c.post(
            "/workers/W2597",
            dict(BASE, sex="", day_to_day_supervised=""),
        )
        self.assertTrue(status.startswith("303"), (status, body[:400]))
        self.assertEqual(self.worker(), [("", "", "employee")])


if __name__ == "__main__":
    unittest.main()
