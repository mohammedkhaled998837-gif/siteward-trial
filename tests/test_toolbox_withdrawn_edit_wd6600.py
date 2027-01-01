"""Withdrawn toolbox talk correction refused until restored.

Hand calculation before running (today 2027-01-11): roster
Sara6600, Omar6600, Mona6600, Lina6600 (4 expected). Talk
2027-01-08 "Fall protction6600" by Nadia6600, Sara and Omar
present: present 2 of 4 = 50.00%, missing 2. Withdrawn
("entered twice6600"), correcting topic/presenter must be
refused naming the withdrawal, values and attendance stand,
no correction history. After restore the same correction
passes once and the count stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxWithdrawnEditWd6600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha6600','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,"
            "hire_date) VALUES(?,?,?,?,?)",
            [
                (1, "S6600", "Sara6600", 1, "2026-06-01"),
                (2, "O6600", "Omar6600", 1, "2026-06-01"),
                (3, "M6600", "Mona6600", 1, "2026-06-01"),
                (4, "L6600", "Lina6600", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_withdrawn_talk_correction_refused_until_restored(self) -> None:
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-08",
                "topic": "Fall protction6600",
                "presenter": "Nadia6600",
                "notes": "Harness check6600",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", body)
        self.assertIn("Missing 2", body)

        status, _h, body = self.c.post(
            "/toolbox/1/withdraw", {"reason": "entered twice6600"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

        correction = {
            "topic": "Fall protection6600",
            "presenter": "Mona6600",
            "notes": "Harness check6600",
            "reason": "topic typo and wrong presenter6600",
            "attendee_1": "1",
            "attendee_2": "1",
        }
        status, _h, body = self.c.post("/toolbox/1/correct", correction)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("withdrawn", body)
        self.assertIn("entered twice6600", body)
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Fall protction6600", body)
        self.assertIn("Nadia6600", body)
        self.assertIn("Present 2 of 4 (50.00%)", body)
        self.assertEqual(body.count("Corrected 2027-01-11"), 0, body)

        status, _h, body = self.c.post(
            "/toolbox/1/restore", {"reason": "it was the only one6600"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _h, body = self.c.post("/toolbox/1/correct", correction)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Fall protection6600", body)
        self.assertIn("Mona6600", body)
        self.assertIn("Present 2 of 4 (50.00%)", body)
        self.assertIn("Missing 2", body)
        self.assertEqual(body.count("Corrected 2027-01-11"), 1, body)


if __name__ == "__main__":
    unittest.main()
