"""Company permit/training counts identity (task 250, defects 158).

Hand calc: Empty250 (no workers) 2 permits; Steel250 1 permit at
Alpha250 + 1 at North250, training 1; unassigned worker U250
training 2; Ghost250 permit 1 unmatched.
All sites: permits shown 2+2+1(unmatched)=5, training 1+2=3.
Site Alpha250: Steel250 permits 1 (North excluded).
Renaming Steel250 keeps its 2 permits.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class CompanyCounts250Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Own250",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Rana",
                "safety_manager_since": "2027-01-01",
            },
        )
        for name in ("Alpha250", "North250"):
            self.c.post(
                "/sites", dict(SITE_ANSWERS, name=name, opened_date="2027-01-01")
            )
        self.alpha = self.sql("SELECT id FROM sites WHERE name='Alpha250'")[0][0]
        for name in ("Empty250", "Steel250"):
            self.c.post("/companies", {"name": name, "kind": "subcontractor"})
        self.steel = self.sql("SELECT id FROM companies WHERE name='Steel250'")[0][0]
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "employment_type,company_id) VALUES('S250','Sam Steel',?,"
            "'subcontractor',?)",
            (self.alpha, self.steel),
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "employment_type,company_id) VALUES('U250','Uma Free',?,"
            "'subcontractor',NULL)",
            (self.alpha,),
        )
        permits = [
            ("P250-1", "Alpha250", "Empty250"),
            ("P250-2", "Alpha250", "Empty250"),
            ("P250-3", "Alpha250", "Steel250"),
            ("P250-4", "North250", "Steel250"),
            ("P250-5", "Alpha250", "Ghost250"),
        ]
        for pid, site, company in permits:
            conn.execute(
                "INSERT INTO permits(permit_id,type,site,company_id,"
                "starts_at,ends_at,state) VALUES(?,'hot_work',?,?,"
                "'2027-03-01T08:00','2027-03-01T16:00','closed')",
                (pid, site, company),
            )
        for rid, worker in (("T250-1", "S250"), ("T250-2", "U250"), ("T250-3", "U250")):
            conn.execute(
                "INSERT INTO training_records(record_id,worker_id,"
                "topic,training_date,expiry_kind) VALUES(?,?,'Fall',"
                "'2027-02-01','none')",
                (rid, worker),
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

    def page(self, query="start=2027-03-01&end=2027-03-31"):
        status, _h, body = self.c.request("GET", f"/companies?{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_counts_identity_and_unmatched_named(self):
        body = self.page()
        self.assertIn("Empty250 workers:", body)
        self.assertIn("permits recorded: 2", body)
        self.assertIn("Steel250 workers:", body)
        self.assertIn("Ghost250", body)
        self.assertIn("No company assigned workers:", body)
        self.assertIn("training records: 2", body)
        self.assertIn("all-time", body)

    def test_site_scope_excludes_other_site_permits(self):
        body = self.page(f"start=2027-03-01&end=2027-03-31&site={self.alpha}")
        steel_line = next(
            ln for ln in body.split("<p>") if ln.startswith("Steel250 workers:")
        )
        self.assertIn("permits recorded: 1", steel_line)

    def test_rename_keeps_permits(self):
        status, _h, _b = self.c.post(
            f"/companies/{self.steel}/edit",
            {
                "name": "Steel250 Renamed",
                "kind": "subcontractor",
                "contact": "",
                "scope": "",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        body = self.page()
        line = next(
            ln for ln in body.split("<p>") if ln.startswith("Steel250 Renamed workers:")
        )
        self.assertIn("permits recorded: 2", line)


if __name__ == "__main__":
    unittest.main()
