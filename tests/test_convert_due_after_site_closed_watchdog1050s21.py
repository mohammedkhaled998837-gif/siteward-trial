"""Converting a drill finding, committee decision or exposure
exceedance into an action due after the site closed is refused.

Hand calculation first (today pinned 2027-01-11): site
Alpha1050S21 opened 2026-12-01. Drill DR-1050S21 on 2027-01-06
(expected 42, accounted 40, missing 2, cadence 90, next due
2027-04-06) with finding due 2027-01-20; committee SC-1050S21 on
2027-01-06 (cadence 30, next 2027-02-05) with decision due
2027-01-20; exposure EX-S21 sampled 2027-01-06, measured 62 vs
limit 50 ug/m3 = 124% over limit. Open actions 0, so closing
Alpha1050S21 on 2027-01-08 stands. Converting each source due
2027-01-20 (after closure 2027-01-08) is refused naming the site
and closure date; open actions stay 0 and all three sources stay
unconverted. Converting the drill finding due 2027-01-08, the
closure day itself, stands: open actions 1, finding linked to
action #1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "street_address": "9 Dock Rd",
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
}


class ConvertDueAfterSiteClosed1050S21Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha1050S21", **SITE})
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-1050S21",
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Dina1050S21",
                "scenario": "Workshop fire1050S21",
                "assembly_point": "Gate B1050S21",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.drill_pk = int(self.sql("SELECT id FROM emergency_drills")[0][0])
        self.post_ok(
            f"/drills/{self.drill_pk}",
            {
                "form": "finding",
                "finding": "Clear stair1050S21",
                "owner": "Mona1050S21",
                "due_date": "2027-01-20",
            },
        )
        self.finding_id = int(self.sql("SELECT id FROM drill_findings")[0][0])
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-1050S21",
                "site_id": "1",
                "meeting_date": "2027-01-06",
                "chair": "Dina1050S21",
                "cadence_days": "30",
                "notes": "January committee",
            },
        )
        self.meeting_pk = int(self.sql("SELECT id FROM committee_meetings")[0][0])
        self.post_ok(
            f"/committee/{self.meeting_pk}",
            {
                "form": "decision",
                "decision": "Refit guard1050S21",
                "owner": "Mona1050S21",
                "due_date": "2027-01-20",
            },
        )
        self.decision_id = int(self.sql("SELECT id FROM committee_decisions")[0][0])
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-S21",
                "site_id": "1",
                "agent": "Silica1050S21",
                "task_area": "Cutting bay1050S21",
                "sampled_date": "2027-01-06",
                "sampled_by": "Lab1050S21",
                "worker_or_area": "Operator1050S21",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "entered by manager1050S21",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S21"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"), [("2027-01-08",)]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def test_convert_due_after_closure_refused_all_three_doors(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(0,)]
        )
        attempts = (
            (
                f"/drills/{self.drill_pk}",
                {
                    "form": "convert",
                    "finding_id": str(self.finding_id),
                    "title": "Clear stair1050S21",
                    "owner": "Mona1050S21",
                    "due_date": "2027-01-20",
                },
            ),
            (
                f"/committee/{self.meeting_pk}",
                {
                    "form": "convert",
                    "decision_id": str(self.decision_id),
                    "title": "Refit guard1050S21",
                    "owner": "Mona1050S21",
                    "due_date": "2027-01-20",
                },
            ),
            (
                "/exposure/1",
                {
                    "form": "convert",
                    "title": "Ventilate cutting bay1050S21",
                    "owner": "Mona1050S21",
                    "due_date": "2027-01-20",
                },
            ),
        )
        for path, fields in attempts:
            status, _h, body = self.c.post(path, fields)
            self.assertFalse(status.startswith("303"), (path, status, body[-600:]))
            self.assertIn("Alpha1050S21", body)
            self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(0,)]
        )
        self.assertEqual(
            self.sql(
                "SELECT action_id FROM drill_findings WHERE id=?", (self.finding_id,)
            ),
            [(None,)],
        )
        self.assertEqual(
            self.sql(
                "SELECT action_id FROM committee_decisions WHERE id=?",
                (self.decision_id,),
            ),
            [(None,)],
        )
        self.assertEqual(
            self.sql("SELECT action_id FROM exposure_samples WHERE id=1"), [(None,)]
        )
        status, _h, body = self.c.post(
            f"/drills/{self.drill_pk}",
            {
                "form": "convert",
                "finding_id": str(self.finding_id),
                "title": "Clear stair1050S21",
                "owner": "Mona1050S21",
                "due_date": "2027-01-08",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        self.assertEqual(
            self.sql(
                "SELECT action_id FROM drill_findings WHERE id=?", (self.finding_id,)
            ),
            [(1,)],
        )
