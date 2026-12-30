"""Unexpected errors are logged locally with context, without
injured persons' names; the screen still says only that nothing
was saved."""

import os
import sqlite3
import tempfile
import unittest

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ErrorLogTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.log = self.db + ".error.log"
        store.connect(self.db).close()
        self.app = SitewardApp(self.db)
        self.c = Client(self.app)
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay544')")
        site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W544','Injured Person544',?)",
            (site,),
        )
        conn.execute(
            "INSERT INTO incidents(case_number,employee_name,site_id,"
            "incident_date,description,case_type,decided,recordable,"
            "outcome) VALUES('2027-01','Injured Person544',?,"
            "'2027-01-10','case','injury',1,1,'J')",
            (site,),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)
        if os.path.exists(self.log):
            os.unlink(self.log)

    def test_error_logged_without_injured_name(self):
        def boom(conn, method, path, q, f, files):
            raise RuntimeError("failed while saving Injured Person544 record")

        self.app.route = boom
        status, _h, body = self.c.request("GET", "/reports?start=2027-01-01")
        self.assertIn("500", status)
        self.assertIn("Nothing was saved", body)
        self.assertNotIn("Injured Person544", body)
        self.assertTrue(os.path.exists(self.log))
        with open(self.log, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("RuntimeError", text)
        self.assertIn("GET /reports", text)
        self.assertIn("[name redacted]", text)
        self.assertNotIn("Injured Person544", text)
        # Query string is not logged (it can carry names).
        self.assertNotIn("start=2027-01-01", text)


if __name__ == "__main__":
    unittest.main()
