"""Incident follow-up done outside its site's life (main1153-site-2).

Hand calculation first (today 2027-01-11): both sites opened
2026-12-01, incidents 2027-01-05, follow-ups due 2027-01-20.
Alpha1153S2 follow-up done 2027-01-09 stands while open (live
done 1 of 2). Closing Alpha1153S2 on 2027-01-08 is refused naming
the follow-up done 2027-01-09; Alpha stays open. Closing it on
2027-01-10 stands. Beta1153S2 closes 2027-01-08 with its follow-up
open; completing it done 2027-01-09 is refused naming Beta1153S2
and 2027-01-08, item stays open; done 2027-01-07 stands (live
done 2 of 2).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupDoneSiteLifeTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co1153S2",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Alpha1153S2", "Beta1153S2"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "3 Ladder Way",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        for site_id, worker in (("1", "WorkerA1153S2"), ("2", "WorkerB1153S2")):
            self.post_ok(
                "/incidents/new",
                {
                    "employee_name": worker,
                    "site_id": site_id,
                    "incident_date": "2027-01-05",
                    "location": "Bay 2",
                    "description": "Fell from ladder1153S2",
                    "body_part": "ankle",
                    "object_substance": "Ladder",
                    "case_type": "injury",
                    "new_case": "1",
                    "work_related": "1",
                    "days_away": "1",
                    "restriction_days": "0",
                    "medical_beyond_first_aid": "1",
                },
            )
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": "FU-A1153S2",
                "incident_id": "1",
                "item": "Replace guard1153S2",
                "owner": "Omar1153S2",
                "due_date": "2027-01-20",
                "status": "done",
                "done_date": "2027-01-09",
                "done_by": "Omar1153S2",
                "evidence_note": "photo filed1153S2",
                "notes": "",
            },
        )
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": "FU-B1153S2",
                "incident_id": "2",
                "item": "Photograph bay1153S2",
                "owner": "Mona1153S2",
                "due_date": "2027-01-20",
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def close(self, site_pk: int, day: str) -> str:
        _status, _h, body = self.c.post(
            f"/sites/{site_pk}/close",
            {"closed_date": day, "closure_reason": "work finished1153S2"},
        )
        return str(body)

    def test_followup_done_site_life(self) -> None:
        _s, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("done: 1", str(page))

        body = self.close(1, "2027-01-08")
        self.assertIn("Alpha1153S2", body)
        self.assertIn("follow-up", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        self.close(1, "2027-01-10")
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-10",)],
        )

        self.close(2, "2027-01-08")
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=2"),
            [("2027-01-08",)],
        )
        _status, _h, body = self.c.post(
            "/incident-followups/2",
            {
                "form": "complete",
                "done_date": "2027-01-09",
                "done_by": "Mona1153S2",
                "evidence_note": "photo filed1153S2",
            },
        )
        self.assertIn("Beta1153S2", str(body))
        self.assertIn("2027-01-08", str(body))
        self.assertEqual(
            self.sql("SELECT status, done_date FROM incident_followups WHERE id=2"),
            [("open", "")],
        )
        self.post_ok(
            "/incident-followups/2",
            {
                "form": "complete",
                "done_date": "2027-01-07",
                "done_by": "Mona1153S2",
                "evidence_note": "photo filed1153S2",
            },
        )
        self.assertEqual(
            self.sql("SELECT status, done_date FROM incident_followups WHERE id=2"),
            [("done", "2027-01-07")],
        )
        _s, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("done: 2", str(page))
