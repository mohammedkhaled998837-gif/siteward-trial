"""Identical live hazard report under a new id is refused.

Hand calculation first: today 2027-01-11, site opened 2026-01-01.
HZ-11100 hazard reported 2027-01-08 by Mona11100 at Bay 11100,
"Guard rail missing11100", immediate action "Area taped11100":
live 1, hazard 1, open 1, converted 0. Resubmitting the identical
report as HZ-11100B is refused naming HZ-11100 and live stays 1.
A different description is a different report: live 2. Importing
the identical standing report as HZ-11100D imports 0. After
withdrawing HZ-11100 (live 1, withdrawn 1) the same content as
HZ-11100C stands: live 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FIELDS = {
    "kind": "hazard",
    "site_id": "1",
    "reported_date": "2027-01-08",
    "reporter": "Mona11100",
    "location": "Bay 11100",
    "description": "Guard rail missing11100",
    "immediate_action": "Area taped11100",
}


class HazardDuplicateReportTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name, opened_date) VALUES('North Yard', '2026-01-01')"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def create(self, report_id, **overrides):
        return self.c.post("/hazards", {"report_id": report_id, **FIELDS, **overrides})

    def live(self):
        return self.sql("SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=0")[0][0]

    def test_identical_live_report_refused_counts_stand(self):
        status, _h, body = self.create("HZ-11100")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 1)

        status, _h, body = self.create("HZ-11100B")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("identical to live report", body)
        self.assertIn("HZ-11100", body)
        self.assertEqual(self.live(), 1)

        status, _h, body = self.create(
            "HZ-11100E", description="Guard rail missing at stair11100"
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 2)

        csv_text = (
            "report_id;kind;site;reported_date;reporter;location;"
            "description;immediate_action\n"
            "HZ-11100D;hazard;North Yard;2027-01-08;Mona11100;"
            "Bay 11100;Guard rail missing11100;Area taped11100\n"
        )
        status, _h, body = self.c.post(
            "/hazards/import",
            {"encoding": "utf-8"},
            files={"file": ("hazards.csv", csv_text.encode())},
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("0 imported", body)
        self.assertIn("HZ-11100", body)
        self.assertEqual(self.live(), 2)

        hz = self.sql("SELECT id FROM hazard_reports WHERE report_id='HZ-11100'")[0][0]
        status, _h, _b = self.c.post(
            f"/hazards/{hz}/withdraw", {"reason": "entered twice11100"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, _h, body = self.create("HZ-11100C")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), 2)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=1"),
            [(1,)],
        )
