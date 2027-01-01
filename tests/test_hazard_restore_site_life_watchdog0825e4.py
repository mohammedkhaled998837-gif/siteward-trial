"""Hazard report restored outside site life (watchdog0825e4).

Hand calculation first (today 2027-01-11): Alpha0825E4 opened
2026-12-01, report HZ-A0825E4 hazard reported 2027-01-09 by
Mona0825E4 at Bay 0825E4, "Guard rail missing0825e4", action
"Area taped0825e4"; live at Alpha0825E4 = 1. Withdrawn, then
Alpha0825E4 closes 2027-01-08 (a withdrawn report does not
block closure); live = 0, withdrawn = 1. Restoring it is
refused naming Alpha0825E4 and 2027-01-08; it stays withdrawn,
live stays 0. Control: Beta0825E4 opened 2026-12-01,
HZ-B0825E4 same words reported 2027-01-07; withdrawn,
Beta0825E4 closes 2027-01-08, restore stands (inside site
life): live at Beta0825E4 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HazardRestoreSiteLifeWatchdog0825e4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0825E4", "Beta0825E4"):
            status, _h, body = self.c.post(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
            self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def report(self, report_id: str, site_id: str, day: str) -> int:
        status, _h, body = self.c.post(
            "/hazards",
            {
                "report_id": report_id,
                "kind": "hazard",
                "site_id": site_id,
                "reported_date": day,
                "reporter": "Mona0825E4",
                "location": "Bay 0825E4",
                "description": "Guard rail missing0825e4",
                "immediate_action": "Area taped0825e4",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        return int(
            self.sql(
                "SELECT id FROM hazard_reports WHERE report_id='" + report_id + "'"
            )[0][0]
        )

    def counts(self, site_id: int) -> tuple[int, int]:
        live = self.sql(
            "SELECT COUNT(*) FROM hazard_reports "
            f"WHERE site_id={site_id} AND withdrawn=0"
        )[0][0]
        withdrawn = self.sql(
            "SELECT COUNT(*) FROM hazard_reports "
            f"WHERE site_id={site_id} AND withdrawn=1"
        )[0][0]
        return int(live), int(withdrawn)

    def close(self, site_id: int) -> None:
        status, _h, body = self.c.post(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e4"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.report("HZ-A0825E4", "1", "2027-01-09")
        self.assertEqual(self.counts(1), (1, 0))
        status, _h, body = self.c.post(
            f"/hazards/{pk}/withdraw", {"reason": "entered twice0825e4"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(1), (0, 1))
        self.close(1)
        status, _h, body = self.c.post(f"/hazards/{pk}/restore", {})
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0825E4", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(1), (0, 1))

        pk_b = self.report("HZ-B0825E4", "2", "2027-01-07")
        self.assertEqual(self.counts(2), (1, 0))
        status, _h, body = self.c.post(
            f"/hazards/{pk_b}/withdraw", {"reason": "entered twice0825e4"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.close(2)
        status, _h, body = self.c.post(f"/hazards/{pk_b}/restore", {})
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(2), (1, 0))
