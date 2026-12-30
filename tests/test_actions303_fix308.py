"""Task 308: breaker-303 action/inspection defects.

Each test fails on the pre-fix code: ghost observation/incident
links on a new action (500 / stored orphan), closing with a
0-byte evidence file and no note, unbounded description/owner/
notes text, an observation dated 2099, and reopen leaving the
old verifier on the open row.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Actions303Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co308",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard308",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def make_inspection(self, notes=""):
        status, headers, body = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2028-06-10",
                "inspector": "Sara308",
                "area": "Slab308",
                "status": "done",
                "notes": notes,
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        return int(headers["Location"].rsplit("/", 1)[1])

    def make_action(self, title="Fix rail308", **extra):
        fields = {
            "title": title,
            "site_id": "1",
            "owner": "Nadia308",
            "due_date": "2028-06-20",
        }
        fields.update(extra)
        status, _h, body = self.c.post("/actions/new", fields)
        self.assertTrue(status.startswith("303"), (status, body))
        return self.sql("SELECT MAX(id) FROM actions")[0][0]

    def test_ghost_observation_and_incident_refused_named(self):
        for field, ghost in (("observation_id", "99999"), ("incident_id", "88888")):
            status, _h, body = self.c.post(
                "/actions/new",
                {
                    "title": "Ghost link308",
                    "site_id": "1",
                    "owner": "Nadia308",
                    "due_date": "2028-06-20",
                    field: ghost,
                },
            )
            self.assertFalse(status.startswith("500"), status)
            self.assertFalse(status.startswith("303"), status)
            self.assertIn(ghost, body)
            self.assertIn("does not exist", body.lower())
            self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        # A real observation link still works.
        insp = self.make_inspection()
        self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2028-06-10",
                "observer": "Sara308",
                "location": "Bay308",
                "severity": "high",
                "description": "Rail missing308",
            },
        )
        obs_id = self.sql("SELECT MAX(id) FROM observations")[0][0]
        aid = self.make_action(observation_id=str(obs_id))
        self.assertEqual(
            self.sql("SELECT observation_id FROM actions WHERE id=?", (aid,)),
            [(obs_id,)],
        )

    def test_close_empty_evidence_file_refused(self):
        aid = self.make_action()
        status, _h, body = self.c.post(
            f"/actions/{aid}",
            {"form": "close", "evidence_note": "", "verified_by": "Vera308"},
            files={"evidence": ("empty308.jpg", b"")},
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("empty308.jpg", body)
        self.assertIn("empty", body.lower())
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)), [("open",)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM photos"), [(0,)])
        # An empty file is refused by name even beside a note, so
        # no 0-byte photo row is ever stored.
        status, _h, body = self.c.post(
            f"/actions/{aid}",
            {"form": "close", "evidence_note": "Refitted308", "verified_by": "Vera308"},
            files={"evidence": ("empty308.jpg", b"")},
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("empty", body.lower())
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)), [("open",)]
        )
        # A real evidence file closes and is stored whole.
        status, _h, body = self.c.post(
            f"/actions/{aid}",
            {"form": "close", "evidence_note": "", "verified_by": "Vera308"},
            files={"evidence": ("proof308.txt", b"evidence308")},
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT status, verified_by FROM actions WHERE id=?", (aid,)),
            [("closed", "Vera308")],
        )
        self.assertEqual(
            self.sql("SELECT filename, length(data) FROM photos"),
            [("proof308.txt", 11)],
        )

    def test_unbounded_text_refused_named_at_limit_kept(self):
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Huge308",
                "description": "x" * 10001,
                "site_id": "1",
                "owner": "o" * 301,
                "due_date": "2028-06-20",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertIn("301", body)
        self.assertIn("300", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        aid = self.make_action(description="x" * 10000, owner="o" * 300)
        self.assertEqual(
            self.sql(
                "SELECT length(description), length(owner) FROM actions WHERE id=?",
                (aid,),
            ),
            [(10000, 300)],
        )
        # Inspection notes and observation description likewise.
        status, _h, body = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2028-06-10",
                "inspector": "Sara308",
                "area": "Slab308",
                "status": "done",
                "notes": "n" * 10001,
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("10001", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM inspections"), [(0,)])
        insp = self.make_inspection(notes="n" * 10000)
        status, _h, body = self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2028-06-10",
                "observer": "Sara308",
                "location": "Bay308",
                "severity": "high",
                "description": "d" * 10001,
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("10001", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM observations"), [(0,)])

    def test_observation_far_future_and_bad_date_refused(self):
        insp = self.make_inspection()
        for bad in ("2099-01-01", "2028-13-40"):
            status, _h, body = self.c.post(
                f"/inspections/{insp}",
                {
                    "form": "observation",
                    "observed_date": bad,
                    "observer": "Sara308",
                    "location": "Bay308",
                    "severity": "high",
                    "description": "Future308",
                },
            )
            self.assertFalse(status.startswith("303"), (bad, status))
            self.assertIn(bad, body)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM observations"), [(0,)])
        # Rework the day after the round is still a real record.
        status, _h, body = self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2028-06-11",
                "observer": "Sara308",
                "location": "Bay308",
                "severity": "high",
                "description": "Rework308",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT observed_date FROM observations"), [("2028-06-11",)]
        )

    def test_reopen_clears_verifier_history_keeps_closure(self):
        aid = self.make_action()
        self.c.post(
            f"/actions/{aid}",
            {"form": "close", "evidence_note": "Refitted308", "verified_by": "Vera308"},
        )
        status, _h, body = self.c.post(
            f"/actions/{aid}", {"form": "reopen", "reason": "Rail loose again308"}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql(
                "SELECT status, closed_date, verified_by, "
                "evidence_note FROM actions WHERE id=?",
                (aid,),
            ),
            [("open", "", "", "")],
        )
        events = [
            r[0]
            for r in self.sql(
                "SELECT event FROM action_history WHERE action_id=? ORDER BY id", (aid,)
            )
        ]
        self.assertIn("closed", events)
        self.assertIn("reopened", events)


if __name__ == "__main__":
    unittest.main()
