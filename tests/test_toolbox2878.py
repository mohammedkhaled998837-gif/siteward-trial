"""Toolbox talks: topic, attendance, who is missing.

Hand calculation first: on 2027-01-06 the site roster expected at
the talk is A, B, C, D, E (5 workers). F was hired 2027-01-07,
G works at the other site, and H's company engagement ended
2027-01-05, so none of them is expected. A, B, C attend:
present 3, missing 2 (D and E), attendance 3/5 = 60.00%.
Correcting attendance to add D gives present 4, missing 1 (E),
4/5 = 80.00%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Toolbox2878Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha2878','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(2,'Beta2878','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO companies(id,name,kind,ended_date) "
            "VALUES(1,'Gone2878','subcontractor','2027-01-05')"
        )
        workers = [
            (1, "A2878", "Ann2878", 1, "2026-06-01", None),
            (2, "B2878", "Bob2878", 1, "2026-06-01", None),
            (3, "C2878", "Cat2878", 1, "2026-06-01", None),
            (4, "D2878", "Dan2878", 1, "2026-06-01", None),
            (5, "E2878", "Eve2878", 1, "2026-06-01", None),
            (6, "F2878", "Fin2878", 1, "2027-01-07", None),
            (7, "G2878", "Gia2878", 2, "2026-06-01", None),
            (8, "H2878", "Hal2878", 1, "2026-06-01", 1),
        ]
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,"
            "hire_date,company_id) VALUES(?,?,?,?,?,?)",
            workers,
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def record(self, **over):
        fields = {
            "site_id": "1",
            "talk_date": "2027-01-06",
            "topic": "Ladder safety2878",
            "presenter": "Nadia2878",
            "notes": "Three points of contact2878",
            "attendee_1": "1",
            "attendee_2": "1",
            "attendee_3": "1",
        }
        fields.update(over)
        fields = {k: v for k, v in fields.items() if v is not None}
        return self.c.post("/toolbox", fields)

    def test_record_shows_present_missing_and_csv(self):
        status, _h, body = self.c.request("GET", "/toolbox?site=1&date=2027-01-06")
        self.assertTrue(status.startswith("200"), body[-300:])
        for name in ("Ann2878", "Dan2878", "Eve2878"):
            self.assertIn(name, body)
        self.assertNotIn("Fin2878", body)
        self.assertNotIn("Gia2878", body)
        self.assertNotIn("Hal2878", body)

        status, headers, body = self.record()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(headers.get("Location"), "/toolbox/1")
        self.assertEqual(
            self.sql(
                "SELECT employee_id,present FROM toolbox_attendance "
                "ORDER BY employee_id"
            ),
            [
                ("A2878", 1),
                ("B2878", 1),
                ("C2878", 1),
                ("D2878", 0),
                ("E2878", 0),
            ],
        )
        status, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertTrue(status.startswith("200"), body[-300:])
        self.assertIn("Present 3 of 5 (60.00%)", body)
        self.assertIn("Missing 2", body)
        self.assertIn("Dan2878", body)
        self.assertIn("Eve2878", body)

        status, _h, body = self.c.request("GET", "/toolbox/1.csv")
        self.assertTrue(status.startswith("200"), body[-300:])
        self.assertIn("employee_id,full_name,attendance", body)
        self.assertIn("A2878,Ann2878,present", body)
        self.assertIn("D2878,Dan2878,missing", body)
        self.assertNotIn("F2878", body)

    def test_duplicate_and_blank_fields_refused_nothing_saved(self):
        status, _h, body = self.record(topic="", presenter="", talk_date="")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        self.assertIn("Topic is required", body)
        self.assertIn("Presenter is required", body)
        self.assertIn("Talk date is required", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_talks"), [(0,)])

        self.record()
        status, _h, body = self.record(topic="ladder SAFETY2878")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        self.assertIn("already recorded", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_talks"), [(1,)])

        # An attendee who is not on this site's expected roster is
        # refused by name, not silently added or dropped.
        status, _h, body = self.record(
            topic="Heat2878",
            attendee_7="1",
            attendee_1=None,
            attendee_2=None,
            attendee_3=None,
        )
        self.assertIn("not expected", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_talks"), [(1,)])

    def test_correct_withdraw_restore_from_screen(self):
        self.record()
        status, _h, body = self.c.post(
            "/toolbox/1/correct",
            {
                "topic": "Ladder safety2878",
                "presenter": "Nadia2878",
                "notes": "Three points of contact2878",
                "reason": "Dan2878 signed late2878",
                "attendee_1": "1",
                "attendee_2": "1",
                "attendee_3": "1",
                "attendee_4": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertIn("Present 4 of 5 (80.00%)", body)
        self.assertIn("Missing 1", body)

        status, _h, body = self.c.post(
            "/toolbox/1/withdraw", {"reason": "Talk never happened2878"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.request("GET", "/toolbox")
        self.assertIn("withdrawn", body)
        self.assertIn("Talk never happened2878", body)

        status, _h, body = self.c.post(
            "/toolbox/1/restore", {"reason": "Sheet found2878"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT withdrawn FROM toolbox_talks WHERE id=1"), [(0,)]
        )


if __name__ == "__main__":
    unittest.main()
