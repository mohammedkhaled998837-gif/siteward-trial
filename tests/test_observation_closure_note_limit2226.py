"""Closing an observation caps its closure note like other long text.

The blank-note, already-closed and withdrawn refusals name their
reason, but the note itself was capped nowhere: a pasted column
shift froze an unbounded note into the observation and the audit
log. A note over 10000 characters is refused by name with its real
length and saves nothing; a note exactly at the limit records whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationClosureNoteLimitTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1))
        self.c = Client(self.app)
        self.c.request("GET", "/settings")  # creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay')")
        conn.execute(
            "INSERT INTO inspections(site_id, inspection_date, inspector,"
            " status, round_id) VALUES(1, '2046-02-03', 'Insp', 'done', 1)"
        )
        conn.execute(
            "INSERT INTO observations(inspection_id, site_id,"
            " observed_date, description) VALUES(1, 1, '2046-02-03',"
            " 'guardrail pin missing')"
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def obs(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT status, length(closure_note) FROM observations WHERE id=1"
        ).fetchone()
        audits = conn.execute(
            "SELECT COUNT(*) FROM audit_log WHERE entity='observation'"
            " AND entity_id='1'"
        ).fetchone()[0]
        conn.close()
        return row, audits

    def test_over_limit_note_refused_by_name_nothing_saved(self):
        status, _h, body = self.c.post(
            "/observations/1/close", {"closure_note": "x" * 10001}
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("Closure note", body)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(self.obs(), (("open", 0), 0))

    def test_at_limit_note_records_whole(self):
        status, _h, _b = self.c.post(
            "/observations/1/close", {"closure_note": "y" * 10000}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.obs(), (("closed", 10000), 1))


if __name__ == "__main__":
    unittest.main()
