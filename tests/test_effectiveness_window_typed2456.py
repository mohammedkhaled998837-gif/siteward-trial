"""Effectiveness follow-up window typed spellings.

Hand fixture: guardrail action closed 2027-01-20, one matching
observation 2027-02-03 (14 days later, inside a 60-day window).
Window "60" counts it. Spellings int() silently accepts ("6_0",
"+60") and whitespace control characters at either end must be
refused by name with nothing checked; Arabic-Indic digits and
tab/spaces around the number record as elsewhere.
"""

import os
import sqlite3
import tempfile
import unittest
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EffectivenessWindowTypedTests(unittest.TestCase):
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

    def check(self, window: str) -> str:
        return self.c.request(
            "GET",
            "/actions/1?match_text=guardrail&window_days=" + quote(window),
        )[2]

    def test_clean_and_arabic_indic_window_counts(self) -> None:
        for window in ("60", "٦٠", " 60\t"):
            body = self.check(window)
            self.assertIn("matching observations since: 1", body, window)

    def test_silent_spellings_and_control_chars_refused(self) -> None:
        for window, named in [
            ("6_0", "6_0"),
            ("+60", "+60"),
            ("60\x0b", "U+000B"),
            ("\x0c60", "U+000C"),
            ("60\x85", "U+0085"),
        ]:
            body = self.check(window)
            self.assertIn(named, body, window)
            self.assertNotIn("matching observations since:", body, window)
