"""Toolbox correction resubmitted unchanged: refused, no history.

Hand calculation first: today 2027-01-11, roster Sara2700,
Omar2700, Mona2700, Lina2700 (4 expected). Talk 2027-01-08,
Sara and Omar present: present 2 of 4 = 50.00%, missing 2.
Correcting the topic and presenter with a reason writes one
history line and the count stands. Resubmitting that same form
with the now-recorded values and the same attendance ticks must
be refused by name and write no second history line. A real
attendance change afterwards (Mona2700 was present too) gives
present 3 of 4 = 75.00%, missing 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxSameCorrection2700Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha2700','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,"
            "hire_date) VALUES(?,?,?,?,?)",
            [
                (1, "S2700", "Sara2700", 1, "2026-06-01"),
                (2, "O2700", "Omar2700", 1, "2026-06-01"),
                (3, "M2700", "Mona2700", 1, "2026-06-01"),
                (4, "L2700", "Lina2700", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_identical_correction_refused_history_stands(self):
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-08",
                "topic": "Fall protction2700",
                "presenter": "Nadia2700",
                "notes": "Harness check2700",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        correction = {
            "topic": "Fall protection2700",
            "presenter": "Mona2700",
            "notes": "Harness check2700",
            "reason": "topic typo and wrong presenter2700",
            "attendee_1": "1",
            "attendee_2": "1",
        }
        status, _h, body = self.c.post("/toolbox/1/correct", correction)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", body)
        self.assertEqual(body.count("Corrected 2027-01-11"), 1, body)

        # Resubmitting the same form changes nothing: refused by
        # name, no second history line, count stands.
        status, _h, body = self.c.post("/toolbox/1/correct", correction)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already stands", body)
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 2 of 4 (50.00%)", body)
        self.assertIn("Missing 2", body)
        self.assertEqual(body.count("Corrected 2027-01-11"), 1, body)

        # A real attendance change still goes through: Mona2700
        # was present too, present 3 of 4 = 75.00%, missing 1.
        changed = dict(correction, attendee_3="1")
        changed["reason"] = "Mona2700 attended too2700"
        status, _h, body = self.c.post("/toolbox/1/correct", changed)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 3 of 4 (75.00%)", body)
        self.assertIn("Missing 1", body)
        self.assertEqual(body.count("Corrected 2027-01-11"), 2, body)


if __name__ == "__main__":
    unittest.main()
