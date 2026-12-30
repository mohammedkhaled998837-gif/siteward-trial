"""Task 143: effectiveness defects found by reviewer 127.

Hand fixture: action closed 2027-01-20 at site 1, window 60 days.
Observations: 2027-02-03 'Scaffold tie127 loose', 2027-02-04 ladder,
2027-02-05 'Strap 100% rated frayed' (literal %), 2027-02-06 cable
with a literal backslash. Cases matching 'scaffold tie127':
2027-02-10 recordable, 2027-02-11 not recordable, 2027-02-12
classification undecided; 2027-02-13 ladder recordable.
Match text is literal words, never a LIKE pattern: '%' finds only
the one row containing a percent sign, 'tie12_' finds nothing.
Matching cases count recordable cases only; not-recordable and
undecided matches are labelled separately, never folded in.
A window too large for the calendar is a named refusal, not a 500.
"""

import os
import sqlite3
import tempfile
import unittest
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EffectivenessDefect143Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eff143 Co",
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
            "(1,'Fix scaffold tie127',1,'Omar','2027-01-15','closed',"
            "'2027-01-10','2027-01-20','Photo of new ties','Layla')"
        )
        for oid, date, desc in [
            (1, "2027-02-03", "Scaffold tie127 loose"),
            (2, "2027-02-04", "Ladder foot damaged"),
            (3, "2027-02-05", "Strap 100% rated frayed"),
            (4, "2027-02-06", "Cable \\ tray cracked"),
        ]:
            conn.execute(
                "INSERT INTO observations(id,site_id,observed_date,"
                "description,withdrawn) VALUES(?,1,?,?,0)",
                (oid, date, desc),
            )
        for iid, date, desc, decided, recordable in [
            (1, "2027-02-10", "Scaffold tie127 fall", 1, 1),
            (2, "2027-02-11", "Scaffold tie127 near miss", 1, 0),
            (3, "2027-02-12", "Scaffold tie127 report", 0, None),
            (4, "2027-02-13", "Ladder fall", 1, 1),
        ]:
            conn.execute(
                "INSERT INTO incidents(id,employee_name,site_id,"
                "incident_date,description,withdrawn,decided,recordable)"
                " VALUES(?,'Worker',1,?,?,0,?,?)",
                (iid, date, desc, decided, recordable),
            )
        conn.commit()
        conn.close()

    def check(self, match, window="60"):
        return self.c.request(
            "GET",
            "/actions/1?match_text=" + quote(match) + "&window_days=" + quote(window),
        )

    def test_percent_is_literal_not_wildcard(self):
        _s, _h, body = self.check("%")
        self.assertIn("matching observations since: 1", body)
        self.assertIn("2027-02-05", body)
        self.assertNotIn("2027-02-03", body)
        self.assertIn("matching cases: 0", body)

    def test_underscore_is_literal_not_wildcard(self):
        _s, _h, body = self.check("scaffold tie12_")
        self.assertIn("matching observations since: 0", body)
        self.assertIn("matching cases: 0", body)
        self.assertNotIn("closed but recurred", body)

    def test_backslash_is_literal(self):
        _s, _h, body = self.check("\\")
        self.assertIn("matching observations since: 1", body)
        self.assertIn("2027-02-06", body)
        self.assertIn("matching cases: 0", body)

    def test_cases_count_recordable_only_others_labelled(self):
        _s, _h, body = self.check("scaffold tie127")
        self.assertIn("matching observations since: 1", body)
        self.assertIn("matching cases: 1", body)
        self.assertIn("2027-02-10", body)
        self.assertIn("matching not-recordable cases: 1", body)
        self.assertIn("2027-02-11", body)
        self.assertIn("matching classification-undecided cases: 1", body)
        self.assertIn("2027-02-12", body)
        self.assertIn("closed but recurred", body)

    def test_huge_window_named_refusal_not_500(self):
        for window in ("999999999", "3000000"):
            status, _h, body = self.check("scaffold tie127", window)
            self.assertTrue(status.startswith("200"), status)
            self.assertIn("too large", body)
            self.assertIn(window, body)
            self.assertNotIn("matching observations since:", body)


if __name__ == "__main__":
    unittest.main()
