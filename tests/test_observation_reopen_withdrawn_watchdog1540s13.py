"""A withdrawn observation is preserved as recorded, reopen included.

Hand scenario, today 2027-01-11: observation 1 observed
2027-01-08, closed with the note "Pin refitted", then withdrawn
as a duplicate. Reopening it while withdrawn must be refused
naming the withdrawal, so the closure note stands and no
"reopened" audit line is written; restoring it brings it back
still closed, and only then does reopening open it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationReopenWithdrawnTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11))
        self.c = Client(self.app)
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay1540S13')")
        conn.execute(
            "INSERT INTO inspections(site_id, inspection_date, inspector,"
            " status, round_id) VALUES(1, '2027-01-08', 'Sara1540S13',"
            " 'done', 1)"
        )
        conn.execute(
            "INSERT INTO observations(inspection_id, site_id,"
            " observed_date, description, status, closure_note)"
            " VALUES(1, 1, '2027-01-08', 'guardrail pin missing',"
            " 'closed', 'Pin refitted')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def obs(self) -> tuple[str, str, int]:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT status, closure_note, withdrawn FROM observations WHERE id=1"
        ).fetchone()
        conn.close()
        return row

    def reopened_audits(self) -> int:
        conn = sqlite3.connect(self.db)
        count = conn.execute(
            "SELECT COUNT(*) FROM audit_log WHERE entity='observation'"
            " AND entity_id='1' AND event='reopened'"
        ).fetchone()[0]
        conn.close()
        return int(count)

    def test_reopen_while_withdrawn_refused_closure_kept(self) -> None:
        status, _h, _b = self.c.post(
            "/observations/1/withdraw", {"reason": "duplicate entry"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.obs(), ("closed", "Pin refitted", 1))

        _status, _h, body = self.c.post(
            "/observations/1/reopen", {"reason": "guard removed again"}
        )
        self.assertIn("withdrawn", body)
        self.assertIn("duplicate entry", body)
        self.assertEqual(self.obs(), ("closed", "Pin refitted", 1))
        self.assertEqual(self.reopened_audits(), 0)

        status, _h, _b = self.c.post(
            "/observations/1/restore", {"reason": "sheet confirmed"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.obs(), ("closed", "Pin refitted", 0))

        status, _h, _b = self.c.post(
            "/observations/1/reopen", {"reason": "guard removed again"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.obs(), ("open", "", 0))
        self.assertEqual(self.reopened_audits(), 1)


if __name__ == "__main__":
    unittest.main()
