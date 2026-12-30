"""Breaker: restoring a withdrawn toolbox talk must not duplicate it.

Hand calculation: expected roster 4. Talk A on 2027-01-06 topic
"Ladder safety", present 2. Withdraw A, record the same site/date/
topic again as talk B, present 3: one live talk, present 3.
Restoring A would make two live talks on the same site/date/topic
and count attendance twice (2 + 3 = 5 present for 4 workers), so
the restore is refused naming talk B; live talks stay 1 and live
present stays 3. Withdrawing B first, restoring A then works.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
    + "".join(
        f"W{i},Worker {i},Fitter,Breaker Yard,2027-01-04,2001-07-08,F,employee,yes\n"
        for i in range(1, 5)
    )
)


class Breaker2909Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Breaker Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Breaker Yard",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        self.worker_ids = [
            row[0] for row in self.sql("SELECT id FROM workers ORDER BY employee_id")
        ]

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def record(self, present_count):
        fields = {
            "site_id": "1",
            "talk_date": "2027-01-06",
            "topic": "Ladder safety",
            "presenter": "Nadia",
            "notes": "",
        }
        for worker_id in self.worker_ids[:present_count]:
            fields[f"attendee_{worker_id}"] = "1"
        return self.c.post("/toolbox", fields)

    def live(self):
        talks = self.sql("SELECT COUNT(*) FROM toolbox_talks WHERE withdrawn=0")[0][0]
        present = self.sql(
            "SELECT COALESCE(SUM(a.present),0) FROM toolbox_attendance a "
            "JOIN toolbox_talks t ON t.id=a.talk_id WHERE t.withdrawn=0"
        )[0][0]
        return talks, present

    def test_restore_refused_when_same_talk_recorded_again(self):
        status, _h, body = self.record(2)
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        talk_a = self.sql("SELECT id FROM toolbox_talks")[0][0]
        self.assertEqual(self.live(), (1, 2))

        status, _h, _b = self.c.post(
            f"/toolbox/{talk_a}/withdraw", {"reason": "Never happened"}
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.record(3)
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        talk_b = self.sql("SELECT id FROM toolbox_talks WHERE withdrawn=0")[0][0]
        self.assertEqual(self.live(), (1, 3))

        status, _h, body = self.c.post(
            f"/toolbox/{talk_a}/restore", {"reason": "Sheet found"}
        )
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("already recorded", body)
        self.assertIn(f"#{talk_b}", body)
        self.assertEqual(self.live(), (1, 3))
        self.assertEqual(
            self.sql("SELECT withdrawn FROM toolbox_talks WHERE id=?", (talk_a,)),
            [(1,)],
        )

        # Once B is withdrawn, restoring A is the one live talk again.
        self.c.post(f"/toolbox/{talk_b}/withdraw", {"reason": "Wrong sheet"})
        status, _h, body = self.c.post(
            f"/toolbox/{talk_a}/restore", {"reason": "Sheet found"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.assertEqual(self.live(), (1, 2))


if __name__ == "__main__":
    unittest.main()
