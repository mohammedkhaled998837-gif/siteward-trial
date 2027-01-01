"""LOTO release reopened after its site closed (main2021s3).

Hand calculation first (today 2027-01-11): Alpha2021S3 opened
2026-12-01, LO-2021S3 applied 2027-01-06 08:00 by Mona2021S3,
released 2027-01-07 09:00 (still locked 0, released 1). Closing
Alpha2021S3 on 2027-01-08 stands. Reopening the release with
event_date 2027-01-11 is refused naming Alpha2021S3 and 2027-01-08;
it stays released (still locked 0, released 1). Control Beta2021S3
closed 2027-01-11, the closure day itself: reopening stands (still
locked 1) and releasing again 2027-01-11 10:00 stands (released 1).
Gamma2021S3 open: reopening stands (still locked 1).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoReopenSiteClosedMain2021S3Tests(unittest.TestCase):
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

    def released_lock(self, site: str, lock_id: str) -> tuple[int, int]:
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
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": str(site_id),
                "equipment": f"Pump {lock_id}",
                "energy_source": "electrical",
                "isolation_point": "MCC disconnect",
                "device_kind": "lock",
                "applied_by": "Mona2021S3",
                "applied_at": "2027-01-06 08:00",
                "work_task": "Replace seal2021S3",
                "notes": "",
            },
        )
        entry_id = int(self.sql("SELECT MAX(id) FROM loto_entries")[0][0])
        self.post_ok(
            f"/loto/{entry_id}",
            {
                "form": "release",
                "released_at": "2027-01-07 09:00",
                "released_by": "Mona2021S3",
            },
        )
        return site_id, entry_id

    def counts(self, entry_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT SUM(released_at=''), SUM(released_at<>'') "
            f"FROM loto_entries WHERE id={entry_id} AND withdrawn=0"
        )

    def reopen(self, entry_id: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/loto/{entry_id}",
            {
                "form": "reopen",
                "reason": "release recorded too early2021S3",
                "actor": "Mona2021S3",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def test_reopen_after_site_closed_refused_closure_day_stands(self) -> None:
        alpha_site, alpha = self.released_lock("Alpha2021S3", "LO-2021S3")
        self.assertEqual(self.counts(alpha), [(0, 1)])
        self.post_ok(
            f"/sites/{alpha_site}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished2021S3"},
        )
        status, body = self.reopen(alpha)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha2021S3", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(alpha), [(0, 1)])

        beta_site, beta = self.released_lock("Beta2021S3", "LO2-2021S3")
        self.post_ok(
            f"/sites/{beta_site}/close",
            {"closed_date": "2027-01-11", "closure_reason": "work finished2021S3"},
        )
        status, body = self.reopen(beta)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(beta), [(1, 0)])
        self.post_ok(
            f"/loto/{beta}",
            {
                "form": "release",
                "released_at": "2027-01-11 10:00",
                "released_by": "Mona2021S3",
            },
        )
        self.assertEqual(self.counts(beta), [(0, 1)])

        _gamma_site, gamma = self.released_lock("Gamma2021S3", "LO3-2021S3")
        status, body = self.reopen(gamma)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(gamma), [(1, 0)])
