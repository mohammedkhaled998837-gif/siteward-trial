"""Exposure sample restored outside site life (watchdog0757b4).

Hand calculation first (today 2027-01-11): Alpha0757B4 opened
2026-12-01, EX-A0757B4 silica 62/50 = 124.00% over limit sampled
2027-01-09. Withdrawn, then Alpha0757B4 closes 2027-01-08 (a
withdrawn sample does not block closure). Restoring is refused
naming Alpha0757B4 and 2027-01-08; it stays withdrawn, live
samples at Alpha0757B4 = 0, withdrawn = 1. Control Beta0757B4
opened 2026-12-01, EX-B0757B4 silica 25/50 = 50.00% under limit
sampled 2027-01-07; withdrawn, Beta0757B4 closes 2027-01-08,
restore stands (inside site life): live = 1, withdrawn = 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_exposure_board3411 import SITE
from tests.test_import_form_bugs import Client


class ExposureRestoreSiteLifeWatchdog0757b4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0757B4", "Beta0757B4"):
            self.post_ok("/sites", {"name": name, **SITE})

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

    def add(self, sample_id: str, site_id: str, measured: str, day: str) -> None:
        self.post_ok(
            "/exposure",
            {
                "sample_id": sample_id,
                "site_id": site_id,
                "agent": "Silica0757B4",
                "task_area": "Cutting bay0757B4",
                "sampled_date": day,
                "sampled_by": "Lab0757B4",
                "worker_or_area": "Operator0757B4",
                "measured_value": measured,
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "entered by manager0757B4",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )

    def counts(self, site_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT withdrawn, COUNT(*) FROM exposure_samples "
            f"WHERE site_id={site_id} GROUP BY withdrawn ORDER BY withdrawn"
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        self.add("EX-A0757B4", "1", "62", "2027-01-09")
        self.post_ok(
            "/exposure/1",
            {
                "form": "withdraw",
                "reason": "entered twice0757B4",
                "actor": "Dana0757B4",
                "event_date": "2027-01-10",
            },
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0757B4"},
        )
        status, _h, body = self.c.post(
            "/exposure/1",
            {
                "form": "restore",
                "reason": "lab confirmed0757B4",
                "actor": "Dana0757B4",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("Alpha0757B4", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(1), [(1, 1)])

        self.add("EX-B0757B4", "2", "25", "2027-01-07")
        self.post_ok(
            "/exposure/2",
            {
                "form": "withdraw",
                "reason": "entered twice0757B4",
                "actor": "Dana0757B4",
                "event_date": "2027-01-10",
            },
        )
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0757B4"},
        )
        self.post_ok(
            "/exposure/2",
            {
                "form": "restore",
                "reason": "lab confirmed0757B4",
                "actor": "Dana0757B4",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.counts(2), [(0, 1)])


if __name__ == "__main__":
    unittest.main()
