"""Effectiveness window with a huge written number.

Hand fixture: guardrail action closed 2027-01-20, one matching
observation 2027-02-03 (14 days later). A window written as 5000
zeros before 60 is the number 60, so it counts the observation.
A window of 5000 nines is refused by name with nothing checked,
never a 500 page from the integer conversion limit.
"""

import os
import sqlite3
import tempfile
import unittest
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EffectivenessWindowHugeTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eff Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Riverside','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO actions(id,title,site_id,owner,due_date,status,"
            "created_date,closed_date,evidence_note,verified_by) VALUES"
            "(1,'Fix guardrail',1,'Omar','2027-01-15','closed',"
            "'2027-01-10','2027-01-20','Photo of new rail','Layla')"
        )
        conn.execute(
            "INSERT INTO observations(id,site_id,observed_date,"
            "description,withdrawn) VALUES"
            "(1,1,'2027-02-03','Guardrail missing at edge',0)"
        )
        conn.commit()
        conn.close()

    def check(self, window: str) -> tuple[int, str]:
        status, _headers, body = self.c.request(
            "GET",
            "/actions/1?match_text=guardrail&window_days=" + quote(window),
        )
        return status, body

    def test_padded_window_reads_and_huge_refused_by_name(self) -> None:
        status, body = self.check("0" * 5000 + "60")
        self.assertEqual(status, "200 OK")
        self.assertIn("matching observations since: 1", body)
        status, body = self.check("9" * 5000)
        self.assertEqual(status, "200 OK")
        self.assertIn("Follow-up window must be a whole number", body)
        self.assertNotIn("matching observations since:", body)
