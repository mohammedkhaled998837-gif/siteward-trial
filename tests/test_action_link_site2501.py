"""A corrective action linked to an observation or injury case at
another site is refused by name, never saved at the wrong site."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionLinkSiteTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Riverside2501", "North2501"):
            status, _h, body = self.c.post(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 River Rd",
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
            self.assertTrue(status.startswith("303"), (status, body))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO observations(id,site_id,observed_date,description)"
            " VALUES(1,1,'2028-06-10','Guardrail gap2501')"
        )
        conn.execute(
            "INSERT INTO incidents(id,employee_name,site_id,incident_date,"
            "description,withdrawn,decided,recordable) VALUES"
            "(1,'Worker2501',1,'2028-06-11','Fell2501',0,1,1)"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def actions(self) -> list[tuple[int, int]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT site_id, COALESCE(observation_id, incident_id)"
            " FROM actions ORDER BY id"
        ).fetchall()
        conn.close()
        return [(int(a), int(b)) for a, b in rows]

    def test_cross_site_link_refused_by_name_nothing_saved(self) -> None:
        for field in ("observation_id", "incident_id"):
            status, _h, body = self.c.post(
                "/actions/new",
                {
                    "title": f"Fix2501 {field}",
                    "site_id": "2",
                    "owner": "Nadia2501",
                    "due_date": "2028-06-20",
                    field: "1",
                },
            )
            self.assertFalse(status.startswith("303"), (field, status, body))
            self.assertIn("Riverside2501", body)
            self.assertIn("North2501", body)
            self.assertEqual(self.actions(), [])

    def test_same_site_link_records(self) -> None:
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix2501 same site",
                "site_id": "1",
                "owner": "Nadia2501",
                "due_date": "2028-06-20",
                "observation_id": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.actions(), [(1, 1)])
