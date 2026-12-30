"""After the owner report: did the
corrective action work? Hand fixture: guardrail action closed
2027-01-20 at Riverside. Matching observations 2027-02-03 and
2027-03-11 (inside 60 days), 2027-04-15 (outside), one at the other
site, one withdrawn, one ladder (no match). Matching case
2027-02-20. Window 60: observations 2, cases 1, recurred.
Window 30: observations 1, cases 0. A ladder action that holds:
0 and 0, no flag. Match text and window are the manager's choice,
never preselected or defaulted."""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EffectivenessTests(unittest.TestCase):
    def setUp(self):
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
            "INSERT INTO sites(id,name,opened_date) VALUES"
            "(1,'Riverside','2027-01-01'),"
            "(2,'North Depot','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO actions(id,title,site_id,owner,due_date,status,"
            "created_date,closed_date,evidence_note,verified_by) VALUES"
            "(1,'Fix guardrail',1,'Omar','2027-01-15','closed',"
            "'2027-01-10','2027-01-20','Photo of new rail','Layla'),"
            "(2,'Fix ladder store',1,'Omar','2027-01-15','closed',"
            "'2027-01-10','2027-01-20','Photo','Layla'),"
            "(3,'Open guardrail job',1,'Omar','2027-02-01','open',"
            "'2027-01-25','','','')"
        )
        for oid, site, date, desc, withdrawn in [
            (1, 1, "2027-02-03", "Guardrail missing at edge", 0),
            (2, 1, "2027-03-11", "Guardrail bent again", 0),
            (3, 1, "2027-04-15", "Guardrail missing late", 0),
            (4, 2, "2027-02-05", "Guardrail missing north", 0),
            (5, 1, "2027-02-06", "Guardrail withdrawn row", 1),
            (6, 1, "2027-02-07", "Ladder foot damaged", 0),
        ]:
            conn.execute(
                "INSERT INTO observations(id,site_id,observed_date,"
                "description,withdrawn) VALUES(?,?,?,?,?)",
                (oid, site, date, desc, withdrawn),
            )
        conn.execute(
            "INSERT INTO incidents(id,employee_name,site_id,"
            "incident_date,description,withdrawn,decided,recordable)"
            " VALUES"
            "(1,'Worker A',1,'2027-02-20','Fell from guardrail gap',0,1,1),"
            "(2,'Worker B',1,'2027-02-21','Guardrail withdrawn case',1,1,1)"
        )
        conn.commit()
        conn.close()

    def check(self, action, match, window):
        return self.c.request(
            "GET", f"/actions/{action}?match_text={match}&window_days={window}"
        )[2]

    def test_recurred_inside_window_exact_counts(self):
        body = self.check(1, "guardrail", "60")
        self.assertIn("closed 2027-01-20", body)
        self.assertIn("matching observations since: 2", body)
        self.assertIn("2027-02-03", body)
        self.assertIn("2027-03-11", body)
        self.assertNotIn("2027-04-15", body)
        self.assertIn("matching cases: 1", body)
        self.assertIn("closed but recurred", body)

    def test_window_is_managers_choice(self):
        body = self.check(1, "guardrail", "30")
        self.assertIn("matching observations since: 1", body)
        self.assertIn("matching cases: 0", body)

    def test_action_that_holds(self):
        body = self.check(2, "ladder store", "60")
        self.assertIn("matching observations since: 0", body)
        self.assertIn("matching cases: 0", body)
        self.assertNotIn("closed but recurred", body)

    def test_no_default_match_or_window(self):
        body = self.c.request("GET", "/actions/1")[2]
        self.assertIn("Effectiveness", body)
        self.assertNotIn("matching observations since:", body)
        body = self.check(1, "", "")
        self.assertIn("Match text is required", body)
        self.assertIn("Follow-up window", body)
        self.assertNotIn("matching observations since:", body)

    def test_open_action_not_checked(self):
        body = self.check(3, "guardrail", "60")
        self.assertIn("not closed", body)
        self.assertNotIn("matching observations since:", body)

    def test_reopen_keeps_closure_history(self):
        self.c.post(
            "/actions/1",
            {"form": "reopen", "reason": "Recurred: observation 2027-02-03 guardrail"},
        )
        body = self.c.request("GET", "/actions/1")[2]
        self.assertIn("Status: open", body)
        self.assertIn("Recurred: observation 2027-02-03", body)


if __name__ == "__main__":
    unittest.main()
