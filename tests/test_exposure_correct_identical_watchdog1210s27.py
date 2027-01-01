"""Exposure sample corrected into an identical standing sample.

Hand calculation first (today 2027-01-11, site Alpha1210S27 opened
2026-12-01): EX-1210S27A silica1210S27 sampled 2027-01-06 by
Lab1210S27, measured 40 against entered limit 50 (under).
EX-1210S27B, same site/agent/task/date/sampler/worker/unit/basis/
period/notes, measured 62 against limit 50 (over). Live 2, over 1,
under 1. Correcting A measured 40 -> 62.0 makes it an exact copy of
B (62.0 is the same value as 62), so it must be refused naming
EX-1210S27B; A stays 40, live 2, over 1 (not over 2). Control:
correcting A measured 40 -> 45 stands (still under 50), live 2,
over 1, under 1.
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


class ExposureCorrectIdenticalWatchdog1210s27Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha1210S27", **SITE})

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

    def fields(self, **over: str) -> dict[str, str]:
        values = {
            "sample_id": "EX-1210S27A",
            "site_id": "1",
            "agent": "Silica1210S27",
            "task_area": "Cutting bay1210S27",
            "sampled_date": "2027-01-06",
            "sampled_by": "Lab1210S27",
            "worker_or_area": "Operator1210S27",
            "measured_value": "40",
            "unit": "ug/m3",
            "limit_value": "50",
            "limit_basis": "entered by manager1210S27",
            "averaging_period": "8-hour TWA",
            "notes": "",
        }
        values.update(over)
        return values

    def correct(self, measured: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/exposure/1",
            {
                "form": "correct",
                "measured_value": measured,
                "limit_value": "50",
                "sampled_by": "Lab1210S27",
                "reason": "lab reissue1210S27",
                "actor": "Dana1210S27",
                "event_date": "2027-01-10",
            },
        )
        return status, str(body)

    def test_correct_into_identical_standing_sample_refused(self) -> None:
        self.post_ok("/exposure", self.fields())
        self.post_ok(
            "/exposure",
            self.fields(sample_id="EX-1210S27B", measured_value="62"),
        )
        status, _h, page = self.c.request("GET", "/exposure")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live samples: 2", page)
        self.assertIn("over limit: 1", page)

        status, body = self.correct("62.0")
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("EX-1210S27B", body)
        self.assertEqual(
            self.sql(
                "SELECT measured_value FROM exposure_samples "
                "WHERE sample_id='EX-1210S27A'"
            ),
            [("40",)],
        )
        status, _h, page = self.c.request("GET", "/exposure")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live samples: 2", page)
        self.assertIn("over limit: 1", page)

        # Control: a correction that is not a copy stands.
        status, body = self.correct("45")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT measured_value FROM exposure_samples "
                "WHERE sample_id='EX-1210S27A'"
            ),
            [("45",)],
        )
        status, _h, page = self.c.request("GET", "/exposure")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live samples: 2", page)
        self.assertIn("over limit: 1", page)


if __name__ == "__main__":
    unittest.main()
