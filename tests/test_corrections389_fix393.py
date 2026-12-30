"""Task 393: breaker-389 corrections edit-form caps.

The create forms cap names at 300 and long text at 10000 and refuse
recorded dates more than a year in the future (task 308), but the
correction/edit forms stored 100000-char text, year-2099 dates, and
a ghost site_id on inspection edit answered 500. Hand example with
today fixed at 2028-06-15: every oversized/far-future edit below is
refused naming the actual length/date and the limit, nothing stored;
boundary values (300 / 10000 chars, a planned round and an action
due date a few years out) still save.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type,"
    "day_to_day_supervised\n"
    "W393,Worker Person393,Carpenter,Yard393,2028-01-10,employee,no\n"
)


class Corrections389Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co393",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard393",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster393.csv", ROSTER.encode())},
        )
        self.assertIn("1 added", body, status)
        status, headers, body = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2028-06-10",
                "inspector": "Sara393",
                "area": "Slab393",
                "status": "done",
                "notes": "round notes393",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.insp = int(headers["Location"].rsplit("/", 1)[1])
        status, _h, body = self.c.post(
            f"/inspections/{self.insp}",
            {
                "form": "observation",
                "observed_date": "2028-06-10",
                "observer": "Sara393",
                "location": "Bay393",
                "severity": "high",
                "description": "Rail missing393",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.obs = self.sql("SELECT MAX(id) FROM observations")[0][0]
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix rail393",
                "site_id": "1",
                "owner": "Nadia393",
                "due_date": "2028-06-20",
                "description": "detail393",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.action = self.sql("SELECT MAX(id) FROM actions")[0][0]

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def test_inspection_edit_caps_ghost_site_and_future_done(self):
        before = self.sql(
            "SELECT site_id,inspection_date,inspector,area,status,notes "
            "FROM inspections WHERE id=?",
            (self.insp,),
        )
        status, _h, body = self.c.post(
            f"/inspections/{self.insp}/edit",
            {
                "site_id": "1",
                "inspection_date": "2099-01-01",
                "inspector": "I" * 5000,
                "area": "A" * 5000,
                "status": "done",
                "notes": "N" * 100000,
            },
        )
        self.assertFalse(status.startswith(("303", "500")), status)
        for named in ("5000", "300", "100000", "10000", "2099-01-01"):
            self.assertIn(named, body)
        self.assertEqual(
            self.sql(
                "SELECT site_id,inspection_date,inspector,area,status,notes "
                "FROM inspections WHERE id=?",
                (self.insp,),
            ),
            before,
        )
        # Ghost site: named refusal, not a 500, nothing saved.
        status, _h, body = self.c.post(
            f"/inspections/{self.insp}/edit",
            {
                "site_id": "99999",
                "inspection_date": "2028-06-10",
                "inspector": "Sara393",
                "area": "Slab393",
                "status": "done",
                "notes": "round notes393",
            },
        )
        self.assertFalse(status.startswith(("303", "500")), status)
        self.assertIn("99999", body)
        self.assertIn("does not exist", body.lower())
        self.assertEqual(
            self.sql("SELECT site_id FROM inspections WHERE id=?", (self.insp,)), [(1,)]
        )
        # Boundary values and a planned round a few years out save.
        status, _h, body = self.c.post(
            f"/inspections/{self.insp}/edit",
            {
                "site_id": "1",
                "inspection_date": "2031-06-10",
                "inspector": "I" * 300,
                "area": "A" * 300,
                "status": "planned",
                "notes": "N" * 10000,
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[:400]))
        self.assertEqual(
            self.sql(
                "SELECT length(inspector),length(notes),status "
                "FROM inspections WHERE id=?",
                (self.insp,),
            ),
            [(300, 10000, "planned")],
        )

    def test_observation_edit_caps_and_future_date(self):
        before = self.sql(
            "SELECT description,location,severity,observer,observed_date "
            "FROM observations WHERE id=?",
            (self.obs,),
        )
        status, _h, body = self.c.post(
            f"/observations/{self.obs}/edit",
            {
                "description": "D" * 100000,
                "location": "L" * 5000,
                "severity": "S" * 5000,
                "observer": "O" * 5000,
                "observed_date": "2099-01-01",
            },
        )
        self.assertFalse(status.startswith(("303", "500")), status)
        for named in ("100000", "10000", "5000", "300", "2099-01-01"):
            self.assertIn(named, body)
        self.assertEqual(
            self.sql(
                "SELECT description,location,severity,observer,observed_date "
                "FROM observations WHERE id=?",
                (self.obs,),
            ),
            before,
        )
        status, _h, body = self.c.post(
            f"/observations/{self.obs}/edit",
            {
                "description": "Rail fixed393",
                "location": "Bay393",
                "severity": "low",
                "observer": "Sara393",
                "observed_date": "2028-06-12",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[:400]))

    def test_action_edit_caps_and_far_future_due(self):
        before = self.sql(
            "SELECT title,description,owner,due_date FROM actions WHERE id=?",
            (self.action,),
        )
        status, _h, body = self.c.post(
            f"/actions/{self.action}/edit",
            {
                "title": "Fix rail393",
                "description": "D" * 100000,
                "site_id": "1",
                "owner": "O" * 5000,
                "due_date": "2099-01-01",
            },
        )
        self.assertFalse(status.startswith(("303", "500")), status)
        for named in ("100000", "10000", "5000", "300", "2099-01-01"):
            self.assertIn(named, body)
        self.assertEqual(
            self.sql(
                "SELECT title,description,owner,due_date FROM actions WHERE id=?",
                (self.action,),
            ),
            before,
        )
        # A due date a few years out is a real commitment, still saves.
        status, _h, body = self.c.post(
            f"/actions/{self.action}/edit",
            {
                "title": "Fix rail393",
                "description": "detail393",
                "site_id": "1",
                "owner": "Nadia393",
                "due_date": "2033-06-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[:400]))

    def test_worker_edit_caps_dates_and_ghost_site(self):
        base = {
            "employee_id": "W393",
            "full_name": "Worker Person393",
            "job_title": "Carpenter",
            "site_id": "1",
            "hire_date": "2028-01-10",
            "employment_type": "employee",
            "date_of_birth": "1990-05-01",
            "sex": "F",
            "address": "1 Home St",
            "day_to_day_supervised": "no",
        }
        before = self.sql(
            "SELECT full_name,hire_date,date_of_birth,site_id "
            "FROM workers WHERE employee_id='W393'"
        )
        status, _h, body = self.c.post(
            "/workers/W393",
            dict(
                base,
                full_name="N" * 100000,
                hire_date="2099-01-01",
                date_of_birth="2099-06-01",
            ),
        )
        self.assertFalse(status.startswith(("303", "500")), status)
        for named in ("100000", "300", "2099-01-01", "2099-06-01"):
            self.assertIn(named, body)
        self.assertEqual(
            self.sql(
                "SELECT full_name,hire_date,date_of_birth,site_id "
                "FROM workers WHERE employee_id='W393'"
            ),
            before,
        )
        # Ghost site, bad sex/supervised values: named, nothing saved.
        status, _h, body = self.c.post(
            "/workers/W393",
            dict(base, site_id="99999", sex="X", day_to_day_supervised="maybe"),
        )
        self.assertFalse(status.startswith(("303", "500")), status)
        self.assertIn("99999", body)
        self.assertEqual(
            self.sql("SELECT site_id,sex FROM workers WHERE employee_id='W393'"),
            [(1, "")],
        )
        # A plain valid correction still saves.
        status, _h, body = self.c.post(
            "/workers/W393", dict(base, job_title="Lead carpenter393")
        )
        self.assertTrue(status.startswith("303"), (status, body[:400]))
        self.assertEqual(
            self.sql("SELECT job_title,sex FROM workers WHERE employee_id='W393'"),
            [("Lead carpenter393", "F")],
        )

    def test_withdraw_reason_cap(self):
        status, _h, body = self.c.post(
            f"/actions/{self.action}/withdraw", {"reason": "R" * 10001}
        )
        self.assertFalse(status.startswith(("303", "500")), status)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (self.action,)),
            [("open",)],
        )


if __name__ == "__main__":
    unittest.main()
