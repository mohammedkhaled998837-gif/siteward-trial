"""Renames and lifecycle-date edits must not orphan existing records.

Breaker703: a live case recorded by typed name only blocked deleting
the worker, but renaming the worker first slipped the guard — the
delete then removed the worker and their hours while the case kept
counting. The same edit screens accepted a site opening date moved
after its hours/cases, a closure date before later hours/cases, and
a hire date moved after the worker's case and hours. Each edit is
refused by name, naming the records it would strand, and saves
nothing; edits that strand nothing still work."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class Rename703Fix708Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2046, 6, 15)))
        self.c.request("GET", "/")  # first request creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name,opened_date,log_arrangement,"
            "expected_duration,is_establishment) VALUES"
            "('Quay708','2046-01-01','own_log','one_year_or_longer',1)"
        )
        conn.execute(
            "INSERT INTO sites(name,opened_date,log_arrangement,"
            "expected_duration,is_establishment) VALUES"
            "('Yard708','2046-01-01','own_log','one_year_or_longer',1)"
        )
        self.quay, self.yard = [
            r[0] for r in conn.execute("SELECT id FROM sites ORDER BY id")
        ]
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "hire_date,employment_type) VALUES"
            "('W708-01','Worker708 Three',?,'2040-03-03','employee')",
            (self.quay,),
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "hire_date,employment_type) VALUES"
            "('W708-02','Plain708 Person',?,'2040-03-03','employee')",
            (self.quay,),
        )
        for month in range(1, 6):
            conn.execute(
                "INSERT INTO hours_entries(employee_id,site_id,"
                "period_start,period_end,hours) VALUES"
                "('W708-01',?,?,?,'40')",
                (self.quay, f"2046-{month:02d}-01", f"2046-{month:02d}-28"),
            )
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,"
            "period_start,period_end,hours) VALUES"
            "('W708-02',?,'2046-03-01','2046-03-31','40')",
            (self.yard,),
        )
        # Live case recorded by typed name only, respelled.
        conn.execute(
            "INSERT INTO incidents(worker_employee_id,employee_name,"
            "site_id,incident_date,description,recordable,decided) "
            "VALUES('','worker708\u200b  three',?,'2046-02-10',"
            "'Cut708',1,1)",
            (self.quay,),
        )
        conn.execute(
            "INSERT INTO incidents(worker_employee_id,employee_name,"
            "site_id,incident_date,description,recordable,decided) "
            "VALUES('W708-02','Plain708 Person',?,'2046-03-10',"
            "'Bruise708',1,1)",
            (self.yard,),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def edit_worker(self, employee_id, **overrides):
        fields = {
            "employee_id": employee_id,
            "full_name": "Worker708 Three",
            "site_id": str(self.quay),
            "hire_date": "2040-03-03",
            "employment_type": "employee",
        }
        fields.update(overrides)
        return self.c.post(f"/workers/{employee_id}", fields)

    def test_rename_blocked_by_live_name_only_case(self):
        status, _h, body = self.edit_worker("W708-01", full_name="Renamed708 Person")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("Worker708 Three", body)
        self.assertIn("no employee ID", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT full_name FROM workers WHERE employee_id='W708-01'"),
            [("Worker708 Three",)],
        )
        # The delete guard still sees the case and the hours stay.
        status, _h, body = self.c.post("/workers/W708-01/delete", {})
        self.assertFalse(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*), SUM(CAST(hours AS REAL)) "
                "FROM hours_entries "
                "WHERE employee_id='W708-01'"
            ),
            [(5, 200.0)],
        )

    def test_rename_without_name_only_case_works(self):
        status, _h, _b = self.edit_worker(
            "W708-02", full_name="Renamed708 Plain", site_id=str(self.yard)
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT full_name FROM workers WHERE employee_id='W708-02'"),
            [("Renamed708 Plain",)],
        )

    def test_site_opened_after_records_refused_named(self):
        fields = dict(SITE_ANSWERS, name="Quay708", opened_date="2046-06-01")
        status, _h, body = self.c.post(f"/sites/{self.quay}", fields)
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2046-06-01", body)
        self.assertIn("before opening", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT opened_date FROM sites WHERE id=?", (self.quay,)),
            [("2046-01-01",)],
        )
        # Moving opening earlier strands nothing and still works.
        fields = dict(SITE_ANSWERS, name="Quay708", opened_date="2045-12-01")
        status, _h, _b = self.c.post(f"/sites/{self.quay}", fields)
        self.assertTrue(status.startswith("303"), status)

    def test_site_close_before_later_records_refused_named(self):
        status, _h, body = self.c.post(
            f"/sites/{self.yard}/close",
            {"closed_date": "2046-02-01", "closure_reason": "work finished708"},
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2046-02-01", body)
        self.assertIn("after closure", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=?", (self.yard,)), [("",)]
        )
        # Closing after the latest record still works.
        status, _h, _b = self.c.post(
            f"/sites/{self.yard}/close",
            {"closed_date": "2046-06-01", "closure_reason": "work finished708"},
        )
        self.assertTrue(status.startswith("303"), status)

    def test_hire_after_records_refused_named(self):
        status, _h, body = self.edit_worker("W708-01", hire_date="2046-07-01")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2046-07-01", body)
        self.assertIn("before hire", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT hire_date FROM workers WHERE employee_id='W708-01'"),
            [("2040-03-03",)],
        )
        # A hire date before the earliest record still works.
        status, _h, _b = self.edit_worker("W708-01", hire_date="2045-12-01")
        self.assertTrue(status.startswith("303"), status)


if __name__ == "__main__":
    unittest.main()
