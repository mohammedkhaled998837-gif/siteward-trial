"""A withdrawn observation is not edited until restored.

Hand calculation (today 2027-01-11): one done round on 2027-01-08
and one open observation from it. Withdrawing the observation with
reason "entered twice4800" makes it withdrawn; editing its
description then must be refused naming the withdrawal and first
reason, with the description standing and zero edited-history
lines. After restore the same edit records exactly one line.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WithdrawnObservationEditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Alpha4800')")
        conn.commit()
        conn.close()
        status, _h, _b = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-08",
                "inspector": "Dana4800",
                "area": "Deck4800",
                "status": "done",
                "notes": "walk4800",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO observations(inspection_id, site_id, observed_date,"
            " description, location, severity, observer) VALUES"
            "(1, 1, '2027-01-08', 'guard pin missing4800', 'Gate4800',"
            " 'high', 'Omar4800')"
        )
        conn.commit()
        conn.close()
        self.edit = {
            "description": "guard pin missing at gate4800",
            "location": "Gate4800",
            "severity": "high",
            "observer": "Omar4800",
            "observed_date": "2027-01-08",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def state(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT description, withdrawn FROM observations WHERE id=1"
        ).fetchone()
        lines = conn.execute(
            "SELECT COUNT(*) FROM audit_log WHERE entity='observation'"
            " AND event='edited'"
        ).fetchone()[0]
        conn.close()
        return row, lines

    def test_withdrawn_edit_refused_restore_allows_it_once(self):
        status, _h, _b = self.c.post(
            "/observations/1/withdraw", {"reason": "entered twice4800"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.state(), (("guard pin missing4800", 1), 0))
        status, _h, body = self.c.post("/observations/1/edit", self.edit)
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already withdrawn", body)
        self.assertIn("entered twice4800", body)
        self.assertEqual(self.state(), (("guard pin missing4800", 1), 0))
        status, _h, _b = self.c.post(
            "/observations/1/restore", {"reason": "sheet confirmed4800"}
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.c.post("/observations/1/edit", self.edit)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.state(), (("guard pin missing at gate4800", 0), 1))


if __name__ == "__main__":
    unittest.main()
