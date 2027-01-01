"""Toolbox topic/presenter correction: old words stay named.

Hand calculation first: today 2027-01-11, site Alpha2455 roster
Sara2455, Omar2455, Mona2455, Lina2455 (4 expected). Talk
2027-01-08, Sara and Omar present: present 2 of 4 = 50.00%,
missing 2. The topic was typed "Fall protction2455" and the
presenter recorded as Nadia2455 when Mona2455 gave the talk.
Correcting both with a reason must leave the count at 2 of 4
(50.00%, missing 2) and the correction history on the talk page
and the attendance CSV must name the old and new topic and
presenter, so the first recording is not silently replaced.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxCorrectionHistory2455Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha2455','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,"
            "hire_date) VALUES(?,?,?,?,?)",
            [
                (1, "S2455", "Sara2455", 1, "2026-06-01"),
                (2, "O2455", "Omar2455", 1, "2026-06-01"),
                (3, "M2455", "Mona2455", 1, "2026-06-01"),
                (4, "L2455", "Lina2455", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_old_topic_and_presenter_named_after_correction(self):
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-08",
                "topic": "Fall protction2455",
                "presenter": "Nadia2455",
                "notes": "Harness check2455",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", body)
        self.assertIn("Missing 2", body)

        status, _h, body = self.c.post(
            "/toolbox/1/correct",
            {
                "topic": "Fall protection2455",
                "presenter": "Mona2455",
                "notes": "Harness check2455",
                "reason": "topic typo and wrong presenter2455",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", body)
        self.assertIn("Missing 2", body)
        self.assertIn("presented by Mona2455", body)
        self.assertIn("Fall protction2455", body)
        self.assertIn("Nadia2455", body)
        self.assertIn("topic typo and wrong presenter2455", body)

        status, _h, body = self.c.request("GET", "/toolbox/1.csv")
        self.assertTrue(status.startswith("200"), body[-300:])
        self.assertIn("Fall protection2455,Mona2455", body)
        self.assertIn("Fall protction2455", body)
        self.assertIn("Nadia2455", body)
        self.assertIn("S2455,Sara2455,present", body)
        self.assertIn("L2455,Lina2455,missing", body)

        # Reopening the program keeps the named history.
        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        _s, _h, body = reopened.request("GET", "/toolbox/1")
        self.assertIn("Fall protction2455", body)
        self.assertIn("Nadia2455", body)


if __name__ == "__main__":
    unittest.main()
