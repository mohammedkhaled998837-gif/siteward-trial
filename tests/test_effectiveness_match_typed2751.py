"""Effectiveness match text read as typed.

Hand fixture: guardrail action closed 2027-01-20, one matching
observation 2027-02-03 (14 days later, inside a 60-day window) and one
Arabic observation the same day. Clean and space/tab-padded match text
count 1. A control character around, inside, or alone as the match text
must be refused naming Match text and its code, with nothing checked;
blank stays required.
"""

import os
import sqlite3
import tempfile
import unittest
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EffectivenessMatchTypedTests(unittest.TestCase):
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
            "(1,1,'2027-02-03','Guardrail missing at edge',0),"
            "(2,1,'2027-02-03','حاجز مفقود عند الحافة',0)"
        )
        conn.commit()
        conn.close()

    def check(self, match: str) -> str:
        return self.c.request(
            "GET",
            "/actions/1?match_text=" + quote(match) + "&window_days=60",
        )[2]

    def test_clean_padded_and_arabic_match_count(self) -> None:
        for match in ("guardrail", " guardrail\t", "حاجز"):
            body = self.check(match)
            self.assertIn("matching observations since: 1", body, match)

    def test_control_chars_refused_by_name(self) -> None:
        for match, code in [
            ("\x0bguardrail", "U+000B"),
            ("guardrail\x85", "U+0085"),
            ("guard\x01rail", "U+0001"),
            ("\x0c", "U+000C"),
        ]:
            body = self.check(match)
            self.assertIn("Match text", body, match)
            self.assertIn(code, body, match)
            self.assertNotIn("matching observations since:", body, match)

    def test_blank_match_still_required(self) -> None:
        body = self.check(" \t")
        self.assertIn("Match text is required", body)
        self.assertNotIn("matching observations since:", body)
