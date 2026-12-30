"""Lone worker board over the check-in register.

Hand calculation first, as of 2027-02-10T12:00. Ann3401 Alpha3401
08:00-16:00 every 60, check-ins 08:55 and 10:20: due 09:00 met,
10:00 missed, 11:00 met, 12:00 missed, 13:00-16:00 not yet due,
so met 2, missed 2, pending 4, on shift with a missed check-in.
Bob3401 Alpha3401 06:00-10:00 every 120, no check-in and no safe
return: due 08:00 and 10:00 both missed, ended not returned.
Cid3401 =Beta3401 09:00-13:00 every 60, check-ins 09:50, 10:55,
11:58: met 3, pending 1, on shift. Dee3401 =Beta3401 07:00-11:00
every 60, check-in 07:55, returned safe 09:30: due 08:00 met,
09:00 missed, later slots not expected, met 1, missed 1, returned.
Eli3401 Alpha3401 next day: not yet started, pending 4. Fay3401
withdrawn, counted apart. Totals: live 5, withdrawn 1, on shift 2,
ended not returned 1, returned 1, not yet started 1, shifts with a
missed check-in 3, missed slots 5, met slots 6 of 11 due = 54.55%,
pending slots 9. Alpha3401 met 2 of 6 due = 33.33%; =Beta3401 met
4 of 5 due = 80.00%. Order: ended not returned, missed on shift,
on shift, not yet started, returned, withdrawn.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

AS_OF = "2027-02-10T12:00"


class LoneBoard3401Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO sites(id,name,opened_date) VALUES(?,?,?)",
            [(1, "Alpha3401", "2027-01-01"), (2, "=Beta3401", "2027-01-01")],
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (i, f"E3401-{i}", name, 1, "2026-06-01")
                for i, name in enumerate(
                    ["Ann3401", "Bob3401", "Cid3401", "Dee3401", "Eli3401", "Fay3401"],
                    start=1,
                )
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

    def schedule(self, worker, site, day, start, end, interval):
        status, headers, _body = self.c.post(
            "/lone-workers",
            {
                "worker_id": str(worker),
                "site_id": str(site),
                "work_date": day,
                "start_time": start,
                "end_time": end,
                "interval_minutes": str(interval),
                "contact_name": "Nadia3401",
                "location": "Gate3401",
                "task": "Watch3401",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        return int(headers["Location"].rsplit("/", 1)[1])

    def check_in(self, shift, at):
        status, _h, body = self.c.post(
            f"/lone-workers/{shift}/check-in",
            {"checked_at": at, "method": "phone", "taken_by": "Nadia3401", "note": ""},
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def seed(self):
        ann = self.schedule(1, 1, "2027-02-10", "08:00", "16:00", 60)
        self.check_in(ann, "2027-02-10T08:55")
        self.check_in(ann, "2027-02-10T10:20")
        self.schedule(2, 1, "2027-02-10", "06:00", "10:00", 120)
        cid = self.schedule(3, 2, "2027-02-10", "09:00", "13:00", 60)
        for at in ("09:50", "10:55", "11:58"):
            self.check_in(cid, f"2027-02-10T{at}")
        dee = self.schedule(4, 2, "2027-02-10", "07:00", "11:00", 60)
        self.check_in(dee, "2027-02-10T07:55")
        status, _h, body = self.c.post(
            f"/lone-workers/{dee}/close",
            {"returned_at": "2027-02-10T09:30", "reason": "back3401"},
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.schedule(5, 1, "2027-02-11", "08:00", "12:00", 60)
        fay = self.schedule(6, 1, "2027-02-10", "08:00", "12:00", 60)
        status, _h, body = self.c.post(
            f"/lone-workers/{fay}/withdraw",
            {"reason": "called off3401"},
        )
        self.assertTrue(status.startswith("303"), (status, body))
        return ann

    def test_board_counts_order_and_csv(self):
        ann = self.seed()
        status, _h, body = self.c.request("GET", f"/lone-board?as_of={AS_OF}")
        self.assertTrue(status.startswith("200"), status)
        for needle in (
            "live shifts: 5",
            "on shift: 2",
            "ended not returned: 1",
            "returned safe: 1",
            "not yet started: 1",
            "shifts with a missed check-in: 3",
            "missed slots: 5",
            "met 6 of 11 due (54.55%)",
            "not yet due slots: 9",
            "withdrawn: 1",
            "Alpha3401",
            "33.33%",
            "=Beta3401",
            "80.00%",
            "Bob3401",
            "ended, not returned",
            "Nadia3401",
        ):
            self.assertIn(needle, body)
        order = [
            body.index(name)
            for name in (
                "Bob3401",
                "Ann3401",
                "Cid3401",
                "Eli3401",
                "Dee3401",
                "Fay3401",
            )
        ]
        self.assertEqual(order, sorted(order))
        status, _h, text = self.c.request("GET", f"/lone-board.csv?as_of={AS_OF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r["as_of"] == AS_OF for r in rows))
        self.assertEqual(
            [r["worker"] for r in rows],
            ["Bob3401", "Ann3401", "Cid3401", "Eli3401", "Dee3401", "Fay3401"],
        )
        self.assertEqual(rows[0]["state"], "ended not returned")
        self.assertEqual(rows[0]["missed_slots"], "2")
        self.assertEqual(rows[1]["met_slots"], "2")
        self.assertEqual(rows[1]["missed_slots"], "2")
        self.assertEqual(rows[1]["pending_slots"], "4")
        self.assertEqual(rows[2]["site"], "'=Beta3401")
        self.assertEqual(rows[5]["state"], "withdrawn")
        self.assertEqual(rows[5]["missed_slots"], "0")
        # A check-in on the register screen moves the board:
        # 11:55 meets Ann's 12:00 slot, missed slots 5 -> 4,
        # met 7 of 11 due = 63.64%.
        self.check_in(ann, "2027-02-10T11:55")
        status, _h, body = self.c.request("GET", f"/lone-board?as_of={AS_OF}")
        self.assertIn("missed slots: 4", body)
        self.assertIn("met 7 of 11 due (63.64%)", body)

    def test_no_as_of_bad_as_of_and_empty(self):
        status, _h, body = self.c.request("GET", "/lone-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("undefined", body)
        self.assertNotIn("missed slots:", body)
        status, _h, body = self.c.request("GET", "/lone-board.csv")
        self.assertIn("as_of is empty", body)
        status, _h, body = self.c.request("GET", "/lone-board?as_of=soon3401")
        self.assertIn("soon3401", body)
        self.assertNotIn("live shifts:", body)
        status, _h, body = self.c.request("GET", f"/lone-board?as_of={AS_OF}")
        self.assertIn("live shifts: 0", body)
        self.assertIn("undefined", body)


if __name__ == "__main__":
    unittest.main()
