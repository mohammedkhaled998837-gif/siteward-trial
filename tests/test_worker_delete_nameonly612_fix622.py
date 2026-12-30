"""A name-only injury case must block deleting that worker by name.

The incident form lets a case be recorded by typing the employee's
full name with no worker link (worker_employee_id empty), and the
duplicate-case guard already treats such a case as the same person.
Deleting the worker anyway removed their hours from the injury-rate
denominator while the case kept counting in the numerator, so the
rate moved retroactively with no warning. The delete guard must
refuse by name when a live case names the worker by full name with
no employee ID — respelled (case, zero-width, extra spaces) names
are the same person — while a withdrawn name-only case does not
block, and the audit detail names it."""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WorkerDeleteNameOnlyTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.request("GET", "/")  # first request creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Pier622')")
        self.site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W622-01','Name Only622',?)",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W622-02','Withdrawn622',?)",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W622-01',?,'2027-01-01',"
            "'2027-01-31','350')",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W622-02',?,'2027-01-01',"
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
            "VALUES(?,?,?,'2027-01-15','Cut622',?,?)",
            (worker_id, name, self.site, recordable, withdrawn),
        )
        conn.commit()
        conn.close()

    def test_name_only_live_case_refused_named(self):
        # Typed name only, respelled: case, zero-width, extra spaces.
        self.seed_case("", "name\u200b  only622", 1)
        status, _h, body = self.c.post("/workers/W622-01/delete", {})
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("W622-01", body)
        self.assertIn("1 injury case(s)", body)
        self.assertIn("1 recordable", body)
        self.assertIn("no employee ID", body)
        self.assertIn("nothing was deleted", body.lower())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W622-01'"), [(1,)]
        )
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries WHERE employee_id='W622-01'"),
            [("350",)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(1,)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='worker' "
                "AND entity_id='W622-01' AND event='deleted'"
            ),
            [(0,)],
        )

    def test_name_only_withdrawn_case_deletes_audited(self):
        self.seed_case("", "Withdrawn622", 1, withdrawn=1)
        status, _h, _b = self.c.post("/workers/W622-02/delete", {})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W622-02'"), [(0,)]
        )
        detail = self.sql(
            "SELECT detail FROM audit_log WHERE "
            "entity='worker' AND entity_id='W622-02' "
            "AND event='deleted'"
        )[0][0]
        self.assertIn("160", detail)
        self.assertIn("1 withdrawn injury case(s)", detail)


if __name__ == "__main__":
    unittest.main()
