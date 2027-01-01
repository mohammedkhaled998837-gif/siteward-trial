"""Effectiveness counts only the live version of an observation.

Hand numbers: action closed 2027-01-20, match guardrail1210S16,
window 60 days (to 2027-03-21). The matching observation observed
2027-02-03 stands in a live round, its superseded predecessor copy
and a withdrawn round copy: matching observations 1, not 3.
Withdrawing the live copy leaves 0 and no recurrence warning.
"""

import os
import sqlite3
import tempfile
import unittest
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EffectivenessSupersededRoundTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha1210S16 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla1210S16",
                "safety_manager_since": "2026-12-01",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) "
            "VALUES(1,'Alpha1210S16','2026-12-01')"
        )
        conn.execute(
            "INSERT INTO actions(id,title,site_id,owner,due_date,status,"
            "created_date,closed_date,evidence_note,verified_by) VALUES"
            "(1,'Refit guardrail1210S16',1,'Omar1210S16','2027-01-15',"
            "'closed','2027-01-10','2027-01-20','Photo','Layla1210S16')"
        )
        for iid, review_status, withdrawn in [
            (1, "", 0),
            (2, "superseded", 0),
            (3, "withdrawn", 1),
        ]:
            conn.execute(
                "INSERT INTO inspections(id,site_id,inspection_date,"
                "inspector,status,withdrawn,review_status) VALUES"
                "(?,1,'2027-02-03','Mona1210S16','finished',?,?)",
                (iid, withdrawn, review_status),
            )
            conn.execute(
                "INSERT INTO observations(id,inspection_id,site_id,"
                "observed_date,description,withdrawn) VALUES"
                "(?,?,1,'2027-02-03','guardrail1210S16 loose',0)",
                (iid, iid),
            )
        conn.commit()
        conn.close()

    def check(self):
        return self.c.request(
            "GET",
            "/actions/1?match_text=" + quote("guardrail1210S16") + "&window_days=60",
        )

    def test_only_live_version_counts(self):
        _s, _h, body = self.check()
        self.assertIn("matching observations since: 1", body)
        self.assertIn("matching cases: 0", body)
        self.assertIn("closed but recurred", body)
        conn = sqlite3.connect(self.db)
        conn.execute("UPDATE observations SET withdrawn=1 WHERE id=1")
        conn.commit()
        conn.close()
        _s, _h, body = self.check()
        self.assertIn("matching observations since: 0", body)
        self.assertNotIn("closed but recurred", body)


if __name__ == "__main__":
    unittest.main()
