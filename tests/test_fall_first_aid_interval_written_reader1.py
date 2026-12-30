"""Fall-area and first-aid check intervals as written (reader round 20).

Hand expectation: check_interval_days is a whole number of days.
- 5000 zeros before 30 is the number 30: a fall area registers
  with interval stored as 30; Arabic-Indic 30 is also 30.
- 5000 nines is past the fall-area limit of 3650: refused by
  name, nothing saved. Superscript two and Arabic-Indic zero
  are refused by name too, not a 500 page.
- 5000 zeros before 7 is the number 7: a first-aid kit
  registers with interval stored as 7, and correcting it with
  5000 zeros before 5 stores 5.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallFirstAidIntervalWrittenTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Reader Site",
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
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def rows(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        found = conn.execute(query).fetchall()
        conn.close()
        return found

    def post_area(self, area_id: str, interval: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/fall-board",
            {
                "area_id": area_id,
                "site_id": "1",
                "location": f"Roof {area_id}",
                "protection_system": "guardrail system",
                "competent_person": "Dana",
                "check_interval_days": interval,
                "opened_date": "2026-12-01",
                "notes": "",
            },
        )
        return status, str(body)

    def test_written_interval_read_or_refused_by_name(self) -> None:
        for area_id, interval in (
            ("FB-HUGE", "9" * 5000),
            ("FB-SUPER", "²"),
            ("FB-ZERO", "٠"),
        ):
            status, body = self.post_area(area_id, interval)
            self.assertTrue(status.startswith("400"), (area_id, status, body[-400:]))
            self.assertIn("from 1 to 3650", body)
        self.assertEqual(self.rows("SELECT area_id FROM fall_areas"), [])

        status, body = self.post_area("FB-PADDED", "0" * 5000 + "30")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.post_area("FB-ARABIC", "٣٠")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.rows(
                "SELECT area_id, check_interval_days FROM fall_areas ORDER BY id"
            ),
            [("FB-PADDED", 30), ("FB-ARABIC", 30)],
        )

        status, _h, body = self.c.post(
            "/first-aid",
            {
                "kit_id": "FA-PADDED",
                "site_id": "1",
                "location": "Gate cabin",
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana",
                "placed_date": "2026-12-28",
                "check_interval_days": "0" * 5000 + "7",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.rows("SELECT kit_id, check_interval_days FROM first_aid_kits"),
            [("FA-PADDED", 7)],
        )
        kit_pk = self.rows("SELECT id FROM first_aid_kits")[0][0]
        status, _h, body = self.c.post(
            f"/first-aid/{kit_pk}",
            {
                "form": "correct",
                "location": "Gate cabin",
                "contents": "bandages; gauze; gloves",
                "check_interval_days": "0" * 5000 + "5",
                "reason": "weekly rule clarified",
                "actor": "Ana",
                "event_date": "2026-12-30",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.rows("SELECT check_interval_days FROM first_aid_kits"),
            [(5,)],
        )
