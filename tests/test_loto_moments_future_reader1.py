"""LOTO applied/released tomorrow refused (real day).

Hand expectation, today pinned 2027-01-11: a lock applied
2027-01-12 08:00 (tomorrow, the one-day typo) cannot have
happened, so it is refused naming the date and entries stay
exactly 0. Applied today 2027-01-11 08:00 records (1, still
locked). Release dated 2027-01-12 09:00 is likewise refused
naming the date and the lock stays still locked; released
today 2027-01-11 09:00 records.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

CREATE = {
    "lock_id": "L-FUT",
    "site_id": "1",
    "equipment": "Pump P1",
    "energy_source": "electrical",
    "isolation_point": "Breaker 4",
    "device_kind": "lock",
    "applied_by": "Dina",
    "work_task": "Seal change",
    "notes": "",
}


class LotoMomentsFutureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "LOTO Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_future_moments_refused(self):
        _s, _h, body = self.c.post(
            "/loto", {**CREATE, "applied_at": "2027-01-12 08:00"}
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM loto_entries"), [(0,)])

        status, _h, body = self.c.post(
            "/loto", {**CREATE, "applied_at": "2027-01-11 08:00"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        pk = self.sql("SELECT id FROM loto_entries")[0][0]

        _s, _h, body = self.c.post(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": "2027-01-12 09:00",
                "released_by": "Dina",
            },
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.sql("SELECT released_at FROM loto_entries"), [("",)])

        self.c.post(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 09:00",
                "released_by": "Dina",
            },
        )
        self.assertEqual(
            self.sql("SELECT released_at FROM loto_entries"),
            [("2027-01-11 09:00",)],
        )
