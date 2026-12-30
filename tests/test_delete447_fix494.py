"""Task 494 / SW-BREAKER447-SITE-DELETE-PERMIT +
SW-BREAKER447-WORKER-DELETE-TRAINING: deleting a site whose only
records are permits (site stored as text) or an issued owner report
(scope = site id), or a worker who has training records or is named
on a permit, must be refused by name — never leave an open permit
naming a deleted site or a current training record a re-imported
different person inherits. A clean delete still works and the audit
detail names the hours removed."""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Delete447Fix494Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.request("GET", "/")  # first request creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Gamma494')")
        conn.execute("INSERT INTO sites(name) VALUES('Empty494')")
        self.site, self.empty = [
            r[0] for r in conn.execute("SELECT id FROM sites ORDER BY id")
        ]
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W494-01','First494',?)",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W494-02','Clean494',?)",
            (self.site,),
        )
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W494-02',?,'2027-01-01',"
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

    def seed(self, q, p=()):
        conn = sqlite3.connect(self.db)
        conn.execute(q, p)
        conn.commit()
        conn.close()

    def test_site_with_only_permit_refused_named(self):
        self.seed(
            "INSERT INTO permits(permit_id,type,site,starts_at,ends_at,"
            "state) VALUES('P494-G','hot_work','gamma494',"
            "'2027-01-05T08:00','2027-01-05T16:00','open')"
        )
        # The permit alone attaches to Gamma494; detach the workers
        # first so no site_id reference masks the permit check.
        self.seed("UPDATE workers SET site_id=NULL")
        self.seed("DELETE FROM hours_entries")
        status, _h, body = self.c.post(f"/sites/{self.site}/delete", {})
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("Gamma494", body)
        self.assertIn("permit", body.lower())
        self.assertIn("nothing was deleted", body.lower())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sites WHERE id=?", (self.site,)), [(1,)]
        )
        self.assertEqual(self.sql("SELECT state FROM permits"), [("open",)])

    def test_site_with_issued_owner_report_refused_named(self):
        self.seed("UPDATE workers SET site_id=NULL")
        self.seed("DELETE FROM hours_entries")
        self.seed(
            "INSERT INTO issued_reports(kind,period_start,period_end,"
            "issued_by,issued_date,payload,scope) VALUES('owner',"
            "'2027-01-01','2027-01-31','Layla494','2027-02-03','{}',?)",
            (str(self.site),),
        )
        status, _h, body = self.c.post(f"/sites/{self.site}/delete", {})
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("issued", body.lower())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sites WHERE id=?", (self.site,)), [(1,)]
        )

    def test_worker_with_training_refused_named(self):
        self.seed(
            "INSERT INTO training_records(record_id,worker_id,topic,"
            "training_date,expiry_kind) VALUES('TR494-9','w494-01',"
            "'Forklift494','2027-01-10','calendar')"
        )
        status, _h, body = self.c.post("/workers/W494-01/delete", {})
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("W494-01", body)
        self.assertIn("training", body.lower())
        self.assertIn("nothing was deleted", body.lower())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W494-01'"), [(1,)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records"), [(1,)])

    def test_worker_named_on_permit_refused_named(self):
        self.seed(
            "INSERT INTO permits(permit_id,type,site,starts_at,ends_at,"
            "state,workers) VALUES('P494-W','hot_work','Gamma494',"
            "'2027-01-05T08:00','2027-01-05T16:00','open',"
            "'W494-02; W494-01')"
        )
        status, _h, body = self.c.post("/workers/W494-01/delete", {})
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("permit", body.lower())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W494-01'"), [(1,)]
        )

    def test_id_correction_moves_training_and_permit_workers(self):
        self.seed(
            "INSERT INTO training_records(record_id,worker_id,topic,"
            "training_date,expiry_kind) VALUES('TR494-8','W494-01',"
            "'Forklift494','2027-01-10','calendar')"
        )
        self.seed(
            "INSERT INTO permits(permit_id,type,site,starts_at,ends_at,"
            "state,workers) VALUES('P494-C','hot_work','Gamma494',"
            "'2027-01-05T08:00','2027-01-05T16:00','open',"
            "'W494-01; W494-02')"
        )
        status, _h, _b = self.c.post(
            "/workers/W494-01",
            {
                "employee_id": "W494-99",
                "full_name": "First494",
                "site_id": str(self.site),
                "employment_type": "employee",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT worker_id FROM training_records"), [("W494-99",)]
        )
        self.assertEqual(
            self.sql("SELECT workers FROM permits"), [("W494-99; W494-02",)]
        )

    def test_clean_worker_and_site_delete_still_work(self):
        status, _h, _b = self.c.post("/workers/W494-02/delete", {})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W494-02'"), [(0,)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(0,)])
        detail = self.sql(
            "SELECT detail FROM audit_log WHERE "
            "entity='worker' AND entity_id='W494-02' "
            "AND event='deleted'"
        )[0][0]
        self.assertIn("160", detail)
        self.assertIn("Clean494", detail)
        status, _h, _b = self.c.post(f"/sites/{self.empty}/delete", {})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sites WHERE id=?", (self.empty,)), [(0,)]
        )


if __name__ == "__main__":
    unittest.main()
