"""Deleting a worker who has injury cases must be refused by name.

The case keeps counting in the injury-rate numerator while the
worker's hours rows (the denominator) would be removed, so the rate
moves retroactively with no warning, and the case is left naming a
worker who no longer exists — the same orphaning the training and
permit refusals already prevent. Correcting the employee ID on the
edit screen moves the cases with the worker instead. A worker whose
only cases are withdrawn can still be deleted, and the audit detail
names those withdrawn cases."""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WorkerDeleteIncidentTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.request("GET", "/")  # first request creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Pier566')")
        self.site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W566-01','Case566',?)",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W566-02','Withdrawn566',?)",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W566-01',?,'2027-01-01',"
            "'2027-01-31','440')",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W566-02',?,'2027-01-01',"
            "'2027-01-31','160')",
            (self.site,),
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

    def seed_case(self, worker_id, name, recordable, withdrawn=0):
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(worker_employee_id,employee_name,"
            "site_id,incident_date,description,recordable,withdrawn) "
            "VALUES(?,?,?,'2027-01-15','Cut566',?,?)",
            (worker_id, name, self.site, recordable, withdrawn),
        )
        conn.commit()
        conn.close()

    def test_worker_with_recordable_case_refused_named(self):
        # Respelled ID on the case still names the same worker.
        self.seed_case("w566-01", "Case566", 1)
        self.seed_case("W566-01", "Case566", 0)
        status, _h, body = self.c.post("/workers/W566-01/delete", {})
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("W566-01", body)
        self.assertIn("2 injury case(s)", body)
        self.assertIn("1 recordable", body)
        self.assertIn("nothing was deleted", body.lower())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W566-01'"), [(1,)]
        )
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries WHERE employee_id='W566-01'"),
            [("440",)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(2,)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='worker' "
                "AND entity_id='W566-01' AND event='deleted'"
            ),
            [(0,)],
        )

    def test_worker_with_only_withdrawn_case_deletes_audited(self):
        self.seed_case("W566-02", "Withdrawn566", 1, withdrawn=1)
        status, _h, _b = self.c.post("/workers/W566-02/delete", {})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W566-02'"), [(0,)]
        )
        detail = self.sql(
            "SELECT detail FROM audit_log WHERE "
            "entity='worker' AND entity_id='W566-02' "
            "AND event='deleted'"
        )[0][0]
        self.assertIn("160", detail)
        self.assertIn("1 withdrawn injury case(s)", detail)


if __name__ == "__main__":
    unittest.main()
