"""Closed observation reopened after its site closed (main1855s1).

Hand calculation first (today 2027-01-11): Alpha1855S1 opened
2026-12-01, round 2027-01-06, observation observed 2027-01-07
closed with a note (open 0, closed 1). Closing Alpha1855S1 on
2027-01-08 stands. Reopening the observation today is refused
naming Alpha1855S1 and 2027-01-08; it stays closed (open 0,
closed 1) with 0 reopened audits. Control Beta1855S1 closed
2027-01-11, the closure day itself: reopening stands (open 1).
Reopening the Alpha1855S1 site: reopening stands (open 1,
reopened audits 1).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationReopenSiteClosedMain1855S1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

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

    def closed_observation(self, site: str, description: str) -> tuple[int, int]:
        self.post_ok(
            "/sites",
            {
                "name": site,
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        site_id = int(self.sql("SELECT MAX(id) FROM sites")[0][0])
        self.post_ok(
            "/inspections",
            {
                "site_id": str(site_id),
                "inspection_date": "2027-01-06",
                "inspector": "Mona1855S1",
                "area": "Deck1855S1",
                "status": "done",
                "notes": "",
            },
        )
        inspection_id = int(self.sql("SELECT MAX(id) FROM inspections")[0][0])
        self.post_ok(
            f"/inspections/{inspection_id}",
            {
                "form": "observation",
                "observed_date": "2027-01-07",
                "observer": "Mona1855S1",
                "location": "Deck edge1855S1",
                "severity": "high",
                "description": description,
            },
        )
        observation_id = int(self.sql("SELECT MAX(id) FROM observations")[0][0])
        self.post_ok(
            f"/observations/{observation_id}/close",
            {"closure_note": "Pin refitted1855S1"},
        )
        return site_id, observation_id

    def counts(self, observation_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT SUM(status='open'), SUM(status='closed') "
            f"FROM observations WHERE id={observation_id} AND withdrawn=0"
        )

    def reopened_audits(self, observation_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM audit_log WHERE entity='observation' "
            f"AND entity_id='{observation_id}' AND event='reopened'"
        )

    def test_reopen_after_site_closed_refused_closure_day_stands(self) -> None:
        alpha_site, alpha = self.closed_observation(
            "Alpha1855S1", "Guard pin missing1855S1"
        )
        self.assertEqual(self.counts(alpha), [(0, 1)])
        self.post_ok(
            f"/sites/{alpha_site}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1855S1"},
        )
        status, _h, body = self.c.post(
            f"/observations/{alpha}/reopen", {"reason": "pin loose again1855S1"}
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1855S1", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(alpha), [(0, 1)])
        self.assertEqual(self.reopened_audits(alpha), [(0,)])

        beta_site, beta = self.closed_observation(
            "Beta1855S1", "Guard pin missing1855S2"
        )
        self.post_ok(
            f"/sites/{beta_site}/close",
            {"closed_date": "2027-01-11", "closure_reason": "work finished1855S1"},
        )
        status, _h, body = self.c.post(
            f"/observations/{beta}/reopen", {"reason": "pin loose again1855S1"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(beta), [(1, 0)])

        self.post_ok(f"/sites/{alpha_site}/reopen", {"reason": "closure wrong1855S1"})
        status, _h, body = self.c.post(
            f"/observations/{alpha}/reopen", {"reason": "pin loose again1855S1"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(alpha), [(1, 0)])
        self.assertEqual(self.reopened_audits(alpha), [(1,)])
