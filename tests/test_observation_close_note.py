"""Closing an observation needs its note, said out loud.

A blank closure note used to redirect silently with the observation
still open, so the screen looked like it had closed. Closing an
already-closed observation likewise overwrote the recorded closure
note, and a withdrawn observation could be closed. Each refusal
names the reason and saves nothing; a real close still works.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationCloseNoteTests(unittest.TestCase):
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
            "SELECT status, closure_note, withdrawn FROM observations WHERE id=1"
        ).fetchone()
        conn.close()
        return row

    def test_blank_note_refused_by_name_stays_open(self):
        status, _h, body = self.c.post("/observations/1/close", {"closure_note": "  "})
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("Closure note is required", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.obs(), ("open", "", 0))

    def test_close_with_note_then_reclose_refused_note_kept(self):
        status, _h, _b = self.c.post(
            "/observations/1/close", {"closure_note": "Pin refitted"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.obs(), ("closed", "Pin refitted", 0))
        status, _h, body = self.c.post(
            "/observations/1/close", {"closure_note": "Other story"}
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("already closed", body)
        self.assertEqual(self.obs(), ("closed", "Pin refitted", 0))

    def test_withdrawn_observation_cannot_be_closed(self):
        conn = sqlite3.connect(self.db)
        conn.execute("UPDATE observations SET withdrawn=1 WHERE id=1")
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/observations/1/close", {"closure_note": "Pin refitted"}
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.obs(), ("open", "", 1))


if __name__ == "__main__":
    unittest.main()
