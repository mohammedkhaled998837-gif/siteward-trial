"""Happened records dated tomorrow are refused, horizon unset.

Today 2027-01-01, tomorrow 2027-01-02. No future-date horizon is
chosen in Settings. Incident/learned/death dates and every other
happened record (hazard report, safety walk done, training done,
first-aid check, drill, visitor entry, heat reading) dated
2027-01-02 must be refused naming the date after today.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.importing_training import parse_training
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

TOMORROW = "2027-01-02"


class HappenedFutureTomorrow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 1)))
        self.c.post("/sites", dict(SITE_ANSWERS, name="SiteFuture"))

    def tearDown(self):
        self.tmp.cleanup()

    def refused(self, path, fields):
        _s, _h, body = self.c.post(path, fields)
        self.assertIn("after today", body, (path, body[-600:]))
        self.assertIn(TOMORROW, body, (path, body[-600:]))

    def test_tomorrow_refused_every_happened_record(self):
        # Incident, learned and death dates, horizon unset.
        self.refused(
            "/incidents/new",
            {
                "employee_name": "WorkerFuture",
                "site_id": "1",
                "incident_date": TOMORROW,
                "learned_date": TOMORROW,
                "date_of_death": TOMORROW,
                "death": "1",
                "description": "fall",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "case_type": "injury",
                "medical_beyond_first_aid": "1",
            },
        )
        cases = [
            ("/hazards", {"reported_date": TOMORROW, "site_id": "1"}),
            ("/safety-walk", {"walk_date": TOMORROW, "site_id": "1"}),
            ("/drills", {"drill_date": TOMORROW, "site_id": "1"}),
            ("/visitors", {"entry_at": TOMORROW + " 09:00", "site_id": "1"}),
            (
                "/heat",
                {"form": "reading", "measured_at": TOMORROW + " 09:00", "site_id": "1"},
            ),
        ]
        # First-aid check on a kit placed today.
        self.c.post(
            "/first-aid",
            {
                "kit_id": "FA-1",
                "site_id": "1",
                "location": "Gate",
                "contents": "bandages",
                "responsible": "Ana",
                "placed_date": "2027-01-01",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        self.refused(
            "/first-aid/1",
            {
                "form": "check",
                "checked_date": TOMORROW,
                "checked_by": "Ana",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        for path, fields in cases:
            with self.subTest(path=path):
                self.refused(path, fields)
        # Training done, through its import door.
        csv_text = (
            "record_id,worker_id,topic,standard,training_date,"
            "trainer_or_evaluator,expiry_kind,expiry_or_review_date,"
            "trigger_event,trigger_date,evidence\n"
            f"T1,W1,Topic,Std,{TOMORROW},Trainer,card_expiry,2028-01-02,,,cert\n"
        )
        _rows, errors, _d = parse_training(
            csv_text,
            worker_ids=["W1"],
            existing_ids=[],
            slash_format=None,
            today=date(2027, 1, 1),
        )
        self.assertTrue(
            any("after today" in e and TOMORROW in e for e in errors), errors
        )


if __name__ == "__main__":
    unittest.main()
