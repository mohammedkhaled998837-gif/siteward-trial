"""Recorded-site create forms, site id as another program wrote it.

Hand expectation first (today 2027-01-11, one recorded site id 1):
a spreadsheet-style site_id written "1.0" already names site 1 in
the shared recorded_site lookup, so each of the seven create
forms that use that lookup (committee meeting, drill, emergency
card, safety walk, subcontractor orientation, visitor entry,
weather stop) records its row on site_id 1, seven rows in all.
Before the fix each insert converted the written text with int()
and crashed (500) on "1.0" after the lookup had accepted it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class RecordedSiteFormsReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Recorded Site R9",
                "street_address": "1 Recorded Way",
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
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_written_site_id_records_on_the_recorded_site(self) -> None:
        forms = (
            (
                "/committee",
                {
                    "meeting_id": "SC-R9",
                    "site_id": "1.0",
                    "meeting_date": "2027-01-05",
                    "chair": "Dina R9",
                    "cadence_days": "30",
                    "notes": "",
                },
                "committee_meetings",
            ),
            (
                "/drills",
                {
                    "drill_id": "DR-R9",
                    "site_id": "1.0",
                    "drill_date": "2027-01-07",
                    "kind": "fire",
                    "conducted_by": "Mona R9",
                    "scenario": "Kitchen fire",
                    "assembly_point": "Gate B",
                    "evacuation_seconds": "100",
                    "expected_headcount": "10",
                    "accounted_headcount": "10",
                    "cadence_days": "90",
                    "notes": "",
                },
                "emergency_drills",
            ),
            (
                "/emergency-card",
                {
                    "card_id": "EC-R9",
                    "site_id": "1.0",
                    "assembly_point": "Gate A",
                    "reporting_means": "radio then phone",
                    "verified_date": "2026-12-01",
                    "verified_by": "Nadia R9",
                    "review_interval_days": "30",
                    "notes": "",
                },
                "emergency_cards",
            ),
            (
                "/safety-walk",
                {
                    "walk_id": "SW-R9",
                    "site_id": "1.0",
                    "walk_date": "2027-01-08",
                    "walked_by": "Manager R9",
                    "area": "Levels 1-2",
                    "notes": "",
                },
                "safety_walks",
            ),
            (
                "/subcontractor-orientation",
                {
                    "session_id": "SO-R9",
                    "site_id": "1.0",
                    "company_name": "Steel R9 Ltd",
                    "session_date": "2027-01-08",
                    "presenter": "Nadia R9",
                    "topics": "site rules, emergency assembly",
                    "notes": "",
                },
                "sub_orientation_sessions",
            ),
            (
                "/visitors",
                {
                    "entry_id": "V-R9",
                    "site_id": "1.0",
                    "person_name": "Amal R9",
                    "kind": "visitor",
                    "company": "Acme R9",
                    "host": "Nadia R9",
                    "purpose": "Delivery",
                    "entry_at": "2027-01-11 08:00",
                    "expected_departure": "2027-01-11 12:00",
                    "induction_confirmed": "yes",
                    "induction_by": "Dina R9",
                    "notes": "",
                },
                "visitor_entries",
            ),
            (
                "/weather-stops",
                {
                    "stop_id": "WS-R9",
                    "site_id": "1.0",
                    "condition": "wind",
                    "measured_value": "52",
                    "unit": "km/h",
                    "threshold_value": "45",
                    "comparison": "at_or_above",
                    "threshold_basis": "Site weather plan section 3",
                    "work_stopped": "Tower crane and roof work",
                    "stopped_at": "2027-01-06 10:00",
                    "resumed_at": "2027-01-06 11:30",
                    "workers_affected": "14",
                    "decided_by": "Mona R9",
                    "notes": "",
                },
                "weather_stops",
            ),
        )
        for path, fields, table in forms:
            status, _h, body = self.c.post(path, fields)
            self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
            self.assertEqual(self.sql(f"SELECT site_id FROM {table}"), [(1,)], path)


if __name__ == "__main__":
    unittest.main()
