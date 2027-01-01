"""Reversing a roster batch must not orphan the text registers.

Hand calc (sheet watchdog0945-site-p1): roster batch #1 adds
W0945P1. Later records name W0945P1 once each: 1 PPE issue,
1 toolbox attendance row, 1 equipment assignment and 1 lone-worker
shift. Reversing batch #1 must refuse naming all four counts and
change nothing (the worker-delete guard already refuses these;
the batch door must not delete past them or crash on the lone
shift's foreign key). Once the four are gone, the same reversal
succeeds and the worker is removed.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "W0945P1,Mona0945P1,Carpenter,Alpha0945P1,2026-12-01,employee\n"
)


class BatchReverseRegistersTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Alpha0945P1",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.commit()
        conn.close()
        return rows

    def test_roster_reversal_refused_while_registers_name_worker(self):
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(1,)])
        worker_pk = self.sql("SELECT id FROM workers")[0][0]
        self.sql(
            "INSERT INTO ppe_issues(issue_id,employee_id,item,"
            "issued_date,issued_by,replacement_interval_days) VALUES"
            "('PPE-0945P1','W0945P1','harness','2027-01-05',"
            "'Stores0945P1',365)"
        )
        self.sql(
            "INSERT INTO toolbox_talks(site_id,talk_date,topic,"
            "presenter,created_date) VALUES"
            "(1,'2027-01-06','Ladders0945P1','Lead0945P1','2027-01-06')"
        )
        self.sql(
            "INSERT INTO toolbox_attendance(talk_id,employee_id,"
            "full_name,present) VALUES(1,'W0945P1','Mona0945P1',1)"
        )
        self.sql(
            "INSERT INTO equipment_items(item_id,kind,description,"
            "site,basis) VALUES('EQ-0945P1','ladder','Ladder0945P1',"
            "'Alpha0945P1','manufacturer')"
        )
        self.sql(
            "INSERT INTO equipment_assignments(item_id,employee_id,"
            "assigned_date) VALUES(1,'W0945P1','2027-01-07')"
        )
        self.sql(
            "INSERT INTO lone_worker_shifts(worker_id,site_id,"
            "work_date,start_time,end_time,interval_minutes,"
            "contact_name,location,created_date) VALUES"
            "(?,1,'2027-01-09','08:00','12:00',60,'Gate0945P1',"
            "'North gate','2027-01-08')",
            (worker_pk,),
        )

        _s, _h, body = self.c.post("/import/batch/1/reverse")
        for named in (
            "W0945P1",
            "1 PPE issue(s)",
            "1 toolbox attendance row(s)",
            "1 equipment assignment(s)",
            "1 lone-worker shift(s)",
            "Nothing was reversed",
        ):
            self.assertIn(named, body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM ppe_issues"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_attendance"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM lone_worker_shifts"), [(1,)])
        self.assertEqual(
            self.sql("SELECT reversed_date FROM applied_files WHERE id=1"),
            [("",)],
        )

        # Later records removed through their own undo paths
        # (deleted directly here to stand for those screens).
        self.sql("DELETE FROM ppe_issues WHERE issue_id='PPE-0945P1'")
        self.sql("DELETE FROM toolbox_attendance WHERE employee_id='W0945P1'")
        self.sql("DELETE FROM equipment_assignments WHERE employee_id='W0945P1'")
        self.sql("DELETE FROM lone_worker_shifts WHERE worker_id=?", (worker_pk,))
        _s, _h, body = self.c.post("/import/batch/1/reverse")
        self.assertIn("Batch #1 reversed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(0,)])


if __name__ == "__main__":
    unittest.main()
