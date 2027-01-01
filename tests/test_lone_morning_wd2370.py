"""QUEUE job 18: missed lone check-in stays named next morning.

Hand calculation first (today 2027-01-11): Ann2370 works alone
2027-01-10 08:00-12:00 with the manager-entered interval of 60
minutes, so check-ins are due 09:00, 10:00, 11:00 and 12:00.
Her 08:55 check-in meets 09:00; with no further check-in and no
safe return, 3 slots are missed (10:00, 11:00, 12:00), last due
2027-01-10 12:00. Next morning Today must name her with site,
location, contact and the 3 missed, and reopening the app must
keep her listed. Bob2370 meets all 4 slots (08:55, 09:55, 10:55,
11:55) so he is not on the card; Carol2370 missed slots but was
recorded returned safe 2027-01-10 12:30, so she is not either.
Recording Ann's check-in on 2027-01-11 07:30 accounts for her
and clears only her from Today; the 3 missed slots stay in the
lone register history.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneMorningWd2370Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha2370','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "A2370", "Ann2370", 1, "2026-06-01"),
                (2, "B2370", "Bob2370", 1, "2026-06-01"),
                (3, "C2370", "Carol2370", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))

    def schedule(self, worker_id: str, location: str) -> int:
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": worker_id,
                "site_id": "1",
                "work_date": "2027-01-10",
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadia2370",
                "location": location,
                "task": "Gate watch2370",
            },
        )
        conn = sqlite3.connect(self.db)
        shift_id = conn.execute(
            "SELECT id FROM lone_worker_shifts WHERE worker_id=?", (worker_id,)
        ).fetchone()[0]
        conn.close()
        return int(shift_id)

    def check_in(self, shift_id: int, at: str) -> None:
        self.post_ok(
            f"/lone-workers/{shift_id}/check-in",
            {
                "checked_at": at,
                "method": "phone2370",
                "taken_by": "Nadia2370",
                "note": "",
            },
        )

    def test_missed_checkin_named_until_accounted_for(self) -> None:
        ann = self.schedule("1", "North gate2370")
        self.check_in(ann, "2027-01-10T08:55")
        bob = self.schedule("2", "South gate2370")
        for at in ("08:55", "09:55", "10:55", "11:55"):
            self.check_in(bob, f"2027-01-10T{at}")
        carol = self.schedule("3", "East gate2370")
        self.check_in(carol, "2027-01-10T08:55")
        self.post_ok(
            f"/lone-workers/{carol}/close",
            {"returned_at": "2027-01-10T12:30", "reason": "Back at base2370"},
        )

        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Lone workers with missed check-ins", body)
        self.assertIn("Ann2370", body)
        self.assertIn("Alpha2370", body)
        self.assertIn("North gate2370", body)
        self.assertIn("Nadia2370", body)
        self.assertIn("3 missed", body)
        self.assertIn("2027-01-10 12:00", body)
        self.assertNotIn("Bob2370", body)
        self.assertNotIn("Carol2370", body)

        # Reopening the app on the same database keeps her listed.
        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        _s, _h, body = reopened.request("GET", "/")
        self.assertIn("Ann2370", body)

        # Her check-in next morning accounts for her: card clears,
        # but the missed history stays in the register.
        self.check_in(ann, "2027-01-11T07:30")
        _s, _h, body = self.c.request("GET", "/")
        self.assertNotIn("Ann2370", body)
        _s, _h, body = self.c.request(
            "GET", f"/lone-workers/{ann}?as_of=2027-01-10T12:00"
        )
        self.assertIn("Met 1, missed 3, not yet due 0", body)
