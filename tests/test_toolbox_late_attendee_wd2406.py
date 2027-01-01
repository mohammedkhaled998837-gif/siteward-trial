"""Toolbox attendee added late: count exact, correction named.

Hand calculation first: today 2027-01-11, site Alpha2406 roster
Sara2406, Omar2406, Mona2406, Lina2406 (4 expected). Talk
2027-01-08 with Sara and Omar present: present 2 of 4 = 50.00%,
missing 2. Mona signed the sheet late; correcting with that reason
adds her: present 3 of 4 = 75.00%, missing 1 (Lina). The talk page
and the attendance CSV must name the correction (date 2027-01-11
and the reason), and a correction without a reason is refused with
the count unchanged.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxLateAttendee2406Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha2406','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,"
            "hire_date) VALUES(?,?,?,?,?)",
            [
                (1, "S2406", "Sara2406", 1, "2026-06-01"),
                (2, "O2406", "Omar2406", 1, "2026-06-01"),
                (3, "M2406", "Mona2406", 1, "2026-06-01"),
                (4, "L2406", "Lina2406", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_late_attendee_correction_named_on_page_and_csv(self):
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-08",
                "topic": "Fall protection2406",
                "presenter": "Nadia2406",
                "notes": "Harness check2406",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", body)
        self.assertIn("Missing 2", body)
        self.assertNotIn("signed the sheet late2406", body)

        status, _h, body = self.c.post(
            "/toolbox/1/correct",
            {
                "topic": "Fall protection2406",
                "presenter": "Nadia2406",
                "notes": "Harness check2406",
                "reason": "Mona2406 signed the sheet late2406",
                "attendee_1": "1",
                "attendee_2": "1",
                "attendee_3": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 3 of 4 (75.00%)", body)
        self.assertIn("Missing 1", body)
        self.assertIn("Mona2406 signed the sheet late2406", body)
        self.assertIn("2027-01-11", body)

        status, _h, body = self.c.request("GET", "/toolbox/1.csv")
        self.assertTrue(status.startswith("200"), body[-300:])
        self.assertIn("M2406,Mona2406,present", body)
        self.assertIn("L2406,Lina2406,missing", body)
        self.assertIn("Mona2406 signed the sheet late2406", body)

        # No reason: refused, count stays 3 of 4.
        status, _h, body = self.c.post(
            "/toolbox/1/correct",
            {
                "topic": "Fall protection2406",
                "presenter": "Nadia2406",
                "notes": "Harness check2406",
                "reason": "",
                "attendee_1": "1",
                "attendee_2": "1",
                "attendee_3": "1",
                "attendee_4": "1",
            },
        )
        self.assertIn("Reason for the correction is required", body)
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 3 of 4 (75.00%)", body)


if __name__ == "__main__":
    unittest.main()
