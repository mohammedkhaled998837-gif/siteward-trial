"""Resubmitting an inspection or observation edit form with the
recorded values is refused by name and writes no audit line.

Hand calculation, before running: today is 2027-01-11. One done
round on 2027-01-08 at North4700, inspector "Dannaa4700", area
"Deck4700", notes "walk4700", with one observation
"Guard4700 missing" at "Bay4700", severity "high", observer
"Dannaa4700", observed 2027-01-08: 1 inspection, 1 observation.
Sending either edit form with exactly those recorded values (the
second-window resubmit) must be refused naming the record, with
zero "edited" audit lines for it. Correcting the inspector and
the observer to "Dana4700" are real edits: one audit line each
naming Dannaa4700 -> Dana4700. Resubmitting either corrected form
must be refused the same way, audit counts still 1 and 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionSameEditWd4700Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "North4700",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-08",
                "inspector": "Dannaa4700",
                "area": "Deck4700",
                "status": "done",
                "notes": "walk4700",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "description": "Guard4700 missing",
                "location": "Bay4700",
                "severity": "high",
                "observer": "Dannaa4700",
                "observed_date": "2027-01-08",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def edit_inspection(self, inspector: str) -> tuple[str, dict[str, str], str]:
        return self.c.post(
            "/inspections/1/edit",
            {
                "site_id": "1",
                "inspection_date": "2027-01-08",
                "inspector": inspector,
                "area": "Deck4700",
                "status": "done",
                "notes": "walk4700",
            },
        )

    def edit_observation(self, observer: str) -> tuple[str, dict[str, str], str]:
        return self.c.post(
            "/observations/1/edit",
            {
                "description": "Guard4700 missing",
                "location": "Bay4700",
                "severity": "high",
                "observer": observer,
                "observed_date": "2027-01-08",
            },
        )

    def edited_count(self, entity: str) -> list[tuple[object, ...]]:
        return self.sql(
            f"SELECT COUNT(*) FROM audit_log WHERE entity='{entity}' AND event='edited'"
        )

    def test_recorded_values_refused_audit_stands(self) -> None:
        status, _h, body = self.edit_inspection("Dannaa4700")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Inspection #1", body)
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.edited_count("inspection"), [(0,)])

        status, _h, body = self.edit_observation("Dannaa4700")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Observation #1", body)
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.edited_count("observation"), [(0,)])

        status, _h, body = self.edit_inspection("Dana4700")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql(
                "SELECT detail FROM audit_log "
                "WHERE entity='inspection' AND event='edited'"
            ),
            [("inspector Dannaa4700 -> Dana4700",)],
        )

        status, _h, body = self.edit_observation("Dana4700")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql(
                "SELECT detail FROM audit_log "
                "WHERE entity='observation' AND event='edited'"
            ),
            [("observer Dannaa4700 -> Dana4700",)],
        )

        status, _h, body = self.edit_inspection("Dana4700")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.edited_count("inspection"), [(1,)])

        status, _h, body = self.edit_observation("Dana4700")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.edited_count("observation"), [(1,)])
        self.assertEqual(self.sql("SELECT inspector FROM inspections"), [("Dana4700",)])
        self.assertEqual(self.sql("SELECT observer FROM observations"), [("Dana4700",)])
