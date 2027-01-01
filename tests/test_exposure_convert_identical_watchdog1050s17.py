"""Converting an exposure exceedance into an identical open action
is refused unless separate work is ticked with a reason.

Hand calculation first (today pinned 2027-01-11): site
Alpha1050S17 opened 2026-12-01. Sample EX-S17 measured 62
against entered limit 50: 62/50 = 124.00% of limit, over limit,
sampled 2027-01-06. An identical open action raised by hand
first (title "Ventilate cutting bay1050S17", owner Mona1050S17,
due 2027-01-20): open actions 1. Converting with the same
title/owner/due and no tick is refused naming action #1; open
actions stay 1 and the sample stays unconverted. Ticked with no
reason is refused too. Ticked with a separate-work reason
stands: open actions 2 and the sample is linked to action #2.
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


class ExposureConvertIdentical1050S17Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha1050S17", **SITE})
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-S17",
                "site_id": "1",
                "agent": "Silica1050S17",
                "task_area": "Cutting bay1050S17",
                "sampled_date": "2027-01-06",
                "sampled_by": "Lab1050S17",
                "worker_or_area": "Operator1050S17",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "entered by manager1050S17",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        self.post_ok(
            "/actions/new",
            {
                "title": "Ventilate cutting bay1050S17",
                "description": "Raised by hand when the lab result came in",
                "site_id": "1",
                "owner": "Mona1050S17",
                "due_date": "2027-01-20",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def convert(self, extra: dict[str, str]) -> tuple[str, str]:
        fields = {
            "form": "convert",
            "title": "Ventilate cutting bay1050S17",
            "owner": "Mona1050S17",
            "due_date": "2027-01-20",
        }
        fields.update(extra)
        status, _h, body = self.c.post("/exposure/1", fields)
        return str(status), str(body)

    def test_convert_identical_open_action_refused_until_ticked(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        status, body = self.convert({})
        self.assertTrue(status.startswith("400"), (status, body[-600:]))
        self.assertIn("identical open action", body)
        self.assertIn("#1", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        self.assertEqual(
            self.sql("SELECT action_id FROM exposure_samples WHERE id=1"),
            [(None,)],
        )
        status, body = self.convert({"confirm_duplicate_action": "1"})
        self.assertTrue(status.startswith("400"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        self.assertEqual(
            self.sql("SELECT action_id FROM exposure_samples WHERE id=1"),
            [(None,)],
        )
        status, body = self.convert(
            {
                "confirm_duplicate_action": "1",
                "duplicate_action_reason": "second bay is separate work1050S17",
            }
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(2,)]
        )
        self.assertEqual(
            self.sql("SELECT action_id FROM exposure_samples WHERE id=1"),
            [(2,)],
        )
