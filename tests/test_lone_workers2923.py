"""Lone/remote worker check-ins: manager interval, missed list.

Hand calculation first. Ann2923 works alone 2027-01-06 08:00-12:00
with the manager-entered interval of 60 minutes, so check-ins are
due 09:00, 10:00, 11:00 and 12:00 (4 slots). Recorded check-ins:
08:55 meets the 09:00 slot, 10:20 is after the 10:00 due time so
that slot stays missed and 10:20 meets 11:00, 12:00 meets 12:00.
As of 12:00: met 3, missed 1 (10:00), not yet due 0.
As of 09:30: met 1, missed 0, not yet due 3.
Bob2923 works alone 08:00-11:00 with interval 90: due 09:30 and
11:00. No check-in, so as of 10:00 missed 1. He is recorded back
safe at 10:15, so as of 12:00 missed is still 1 and the 11:00 slot
is no longer expected.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LoneWorkers2923Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha2923','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "A2923", "Ann2923", 1, "2026-06-01"),
                (2, "B2923", "Bob2923", 1, "2026-06-01"),
            ],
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

    def schedule(self, **over):
        fields = {
            "worker_id": "1",
            "site_id": "1",
            "work_date": "2027-01-06",
            "start_time": "08:00",
            "end_time": "12:00",
            "interval_minutes": "60",
            "contact_name": "Nadia2923",
            "location": "North gate2923",
            "task": "Gate watch2923",
        }
        fields.update(over)
        fields = {k: v for k, v in fields.items() if v is not None}
        return self.c.post("/lone-workers", fields)

    def check_in(self, shift_id, at, **over):
        fields = {
            "checked_at": at,
            "method": "phone2923",
            "taken_by": "Nadia2923",
            "note": "",
        }
        fields.update(over)
        return self.c.post(f"/lone-workers/{shift_id}/check-in", fields)

    def test_schedule_checkins_and_missed_list(self):
        status, _h, body = self.schedule()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        ann = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        for at in ("2027-01-06T08:55", "2027-01-06T10:20", "2027-01-06T12:00"):
            status, _h, body = self.check_in(ann, at)
            self.assertTrue(status.startswith("303"), (at, status, body[-400:]))
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2027-01-06T12:00")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Met 3, missed 1, not yet due 0", body)
        self.assertIn("Missed check-ins", body)
        self.assertIn("Ann2923", body)
        self.assertIn("2027-01-06 10:00", body)
        self.assertIn("Nadia2923", body)
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2027-01-06T09:30")
        self.assertIn("Met 1, missed 0, not yet due 3", body)
        # Bob: interval 90, no check-in, back safe before last slot.
        status, _h, body = self.schedule(
            worker_id="2",
            end_time="11:00",
            interval_minutes="90",
            location="Pump house2923",
            task="Pump rounds2923",
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        bob = self.sql("SELECT id FROM lone_worker_shifts WHERE worker_id=2")[0][0]
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2027-01-06T10:00")
        self.assertIn("Bob2923", body)
        self.assertIn("2027-01-06 09:30", body)
        status, _h, body = self.c.post(
            f"/lone-workers/{bob}/close",
            {"returned_at": "2027-01-06T10:15", "reason": "Back at base2923"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.request(
            "GET", f"/lone-workers/{bob}?as_of=2027-01-06T12:00"
        )
        self.assertIn("Met 0, missed 1, not yet due 0", body)
        self.assertIn("Returned safe", body)
        # CSV export: one row per expected slot, status as of entered.
        status, _h, body = self.c.request(
            "GET", "/lone-workers.csv?as_of=2027-01-06T12:00"
        )
        self.assertTrue(status.startswith("200"), status)
        lines = body.strip().splitlines()
        self.assertEqual(len(lines), 1 + 4 + 1)  # header + Ann 4 + Bob 1
        self.assertIn("missed", body)
        self.assertIn("2027-01-06 10:00", body)

    def test_interval_and_times_are_the_managers_own(self):
        for over, needle in (
            ({"interval_minutes": ""}, "interval"),
            ({"interval_minutes": "0"}, "interval"),
            ({"interval_minutes": "-30"}, "interval"),
            ({"interval_minutes": "hourly"}, "interval"),
            ({"end_time": "08:00"}, "end"),
            ({"end_time": "07:00"}, "end"),
            ({"contact_name": ""}, "contact"),
            ({"worker_id": ""}, "worker"),
        ):
            status, _h, body = self.schedule(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body.lower(), over)
            self.assertEqual(
                self.sql("SELECT COUNT(*) FROM lone_worker_shifts"), [(0,)], over
            )
        # The same worker, date and start is not scheduled twice.
        self.schedule()
        status, _h, body = self.schedule()
        self.assertIn("already scheduled", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_shifts"), [(1,)])

    def test_checkin_refusals_and_withdraw_restore(self):
        self.schedule()
        ann = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        status, _h, body = self.check_in(ann, "2027-01-06T07:59")
        self.assertIn("before the shift start", body)
        self.check_in(ann, "2027-01-06T08:55")
        status, _h, body = self.check_in(ann, "2027-01-06T08:55")
        self.assertIn("already recorded", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(1,)])
        status, _h, body = self.c.post(
            f"/lone-workers/{ann}/withdraw", {"reason": "Shift cancelled2923"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.check_in(ann, "2027-01-06T09:55")
        self.assertIn("withdrawn", body)
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2027-01-06T12:00")
        self.assertNotIn("Met 3", body)
        self.assertIn("withdrawn", body)
        status, _h, body = self.c.post(
            f"/lone-workers/{ann}/restore", {"reason": "Shift back on2923"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2027-01-06T12:00")
        self.assertIn("Met 1, missed 3, not yet due 0", body)

    def test_restore_and_same_moment_cannot_duplicate(self):
        # The same check-in moment written another way is one moment.
        self.schedule()
        ann = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        self.check_in(ann, "2027-01-06T08:55")
        status, _h, body = self.check_in(ann, "2027-01-06 08:55")
        self.assertIn("already recorded", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_checkins"), [(1,)])
        # Withdraw, schedule the same shift again, then restoring the
        # withdrawn one would leave two live identical shifts.
        self.c.post(f"/lone-workers/{ann}/withdraw", {"reason": "Rota changed2923"})
        status, _h, _b = self.schedule()
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.c.post(
            f"/lone-workers/{ann}/restore", {"reason": "Undo2923"}
        )
        self.assertIn("already scheduled", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lone_worker_shifts WHERE withdrawn=0"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
