"""Converted action edited due before its source (watchdog0909 k2).

Hand calculation BEFORE running (today 2027-01-11):
- Site Alpha0909K2 opened 2026-12-01.
- Hazard HZ-0909K2 reported 2027-01-06, converted due 2027-01-20
  (action 1, open). Edit due 2027-01-05 (1 day before report):
  refused naming HZ-0909K2, 2027-01-06 and 2027-01-05; due stays
  2027-01-20. Control 2027-01-06 stands, then 2027-01-21 stands.
- Committee MTG-0909K2 held 2027-01-05, cadence 30: next due
  2027-02-04. Decision due 2027-01-20 converted (action 2, open).
  Edit due 2027-01-04: refused naming MTG-0909K2, 2027-01-05 and
  2027-01-04; due stays 2027-01-20. Control 2027-01-05 stands,
  then 2027-01-21 stands.
- Exposure EX-0909K2 sampled 2027-01-07, measured 62, entered
  limit 50: 124.00% of limit, over. Converted due 2027-01-20
  (action 3, open). Edit due 2027-01-06: refused naming
  EX-0909K2, 2027-01-07 and 2027-01-06; due stays 2027-01-20.
  Control 2027-01-07 stands, then 2027-01-21 stands.
- Final: 3 actions, all open, all due 2027-01-21.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ConvertedActionEditDueWatchdog0909K2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0909K2",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        # Hazard report converted to action 1.
        self.post_ok(
            "/hazards",
            {
                "report_id": "HZ-0909K2",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-06",
                "reporter": "Mona0909K2",
                "location": "Bay 3",
                "description": "Guard rail missing0909K2",
                "immediate_action": "Area taped off",
            },
        )
        hazard_pk = self.sql("SELECT id FROM hazard_reports")[0][0]
        self.post_ok(
            f"/hazards/{hazard_pk}/convert",
            {
                "title": "Refit guard rail0909K2",
                "owner": "Sara0909K2",
                "due_date": "2027-01-20",
            },
        )
        # Committee decision converted to action 2.
        self.post_ok(
            "/committee",
            {
                "meeting_id": "MTG-0909K2",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Dina0909K2",
                "cadence_days": "30",
                "notes": "January committee0909K2",
            },
        )
        meeting_pk = self.sql("SELECT id FROM committee_meetings")[0][0]
        self.post_ok(
            f"/committee/{meeting_pk}",
            {
                "form": "decision",
                "decision": "Order gloves0909K2",
                "owner": "Omar0909K2",
                "due_date": "2027-01-20",
            },
        )
        decision_pk = self.sql("SELECT id FROM committee_decisions")[0][0]
        self.post_ok(
            f"/committee/{meeting_pk}",
            {
                "form": "convert",
                "decision_id": str(decision_pk),
                "title": "Order gloves0909K2",
                "owner": "Omar0909K2",
                "due_date": "2027-01-20",
            },
        )
        # Exposure exceedance converted to action 3.
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-0909K2",
                "site_id": "1",
                "agent": "Respirable crystalline silica",
                "task_area": "Cutting bay",
                "sampled_date": "2027-01-07",
                "sampled_by": "Lab0909K2",
                "worker_or_area": "Saw operator",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "cited standard, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        sample_pk = self.sql("SELECT id FROM exposure_samples")[0][0]
        self.post_ok(
            f"/exposure/{sample_pk}",
            {
                "form": "convert",
                "title": "Wet cutting0909K2",
                "owner": "Nadia0909K2",
                "due_date": "2027-01-20",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query).fetchall()
        finally:
            conn.close()

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def edit_due(
        self, action_id: int, title: str, owner: str, due: str
    ) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/actions/{action_id}/edit",
            {"title": title, "owner": owner, "due_date": due, "site_id": "1"},
        )
        return str(status), str(body)

    def check_source(
        self,
        action_id: int,
        title: str,
        owner: str,
        before: str,
        source_id: str,
        source_date: str,
    ) -> None:
        status, body = self.edit_due(action_id, title, owner, before)
        self.assertFalse(status.startswith("303"), (status, body[-300:]))
        self.assertIn(source_id, body)
        self.assertIn(source_date, body)
        self.assertIn(before, body)
        self.assertEqual(
            self.sql(f"SELECT due_date FROM actions WHERE id={action_id}"),
            [("2027-01-20",)],
        )
        status, body = self.edit_due(action_id, title, owner, source_date)
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        status, body = self.edit_due(action_id, title, owner, "2027-01-21")
        self.assertTrue(status.startswith("303"), (status, body[-300:]))

    def test_edit_due_before_source_refused(self) -> None:
        self.assertEqual(
            self.sql("SELECT id, status, due_date FROM actions ORDER BY id"),
            [
                (1, "open", "2027-01-20"),
                (2, "open", "2027-01-20"),
                (3, "open", "2027-01-20"),
            ],
        )
        self.check_source(
            1,
            "Refit guard rail0909K2",
            "Sara0909K2",
            "2027-01-05",
            "HZ-0909K2",
            "2027-01-06",
        )
        self.check_source(
            2,
            "Order gloves0909K2",
            "Omar0909K2",
            "2027-01-04",
            "MTG-0909K2",
            "2027-01-05",
        )
        self.check_source(
            3,
            "Wet cutting0909K2",
            "Nadia0909K2",
            "2027-01-06",
            "EX-0909K2",
            "2027-01-07",
        )
        self.assertEqual(
            self.sql("SELECT status, due_date FROM actions ORDER BY id"),
            [("open", "2027-01-21")] * 3,
        )


if __name__ == "__main__":
    unittest.main()
