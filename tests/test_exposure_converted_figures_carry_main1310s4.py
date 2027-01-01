"""Corrected exposure figures carry into the converted action.

Hand first, today 2027-01-11, site opened 2026-12-01:
EX1310S4-A measured 62, limit 50 ug/m3: 62/50 = 124.00% of limit,
over, converted due 2027-01-20; the action description copies
"measured 62 ... limit 50 (124.00% of limit...)". Correcting
measured 62 -> 75 (75/50 = 150.00%, still over) must carry: the
description reads measured 75 and 150.00%. Correcting limit
50 -> 60 (75/60 = 125.00%) carries limit 60 and 125.00%. A
description deliberately rewritten by hand is untouched by a
later correction measured 75 -> 90 (90/60 = 150.00%).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExposureConvertedFiguresCarryMain1310S4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1310S4",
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
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX1310S4-A",
                "site_id": "1",
                "agent": "Respirable crystalline silica",
                "task_area": "Cutting bay",
                "sampled_date": "2027-01-06",
                "sampled_by": "Lab1310S4",
                "worker_or_area": "Saw operator",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM exposure_samples")[0][0])
        self.post_ok(
            f"/exposure/{self.pk}",
            {
                "form": "convert",
                "title": "Wet cutting controls1310S4",
                "owner": "Mona1310S4",
                "due_date": "2027-01-20",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def description(self) -> str:
        return str(self.sql("SELECT description FROM actions")[0][0])

    def correct(self, measured: str, limit: str) -> None:
        self.post_ok(
            f"/exposure/{self.pk}",
            {
                "form": "correct",
                "measured_value": measured,
                "limit_value": limit,
                "sampled_by": "Lab1310S4",
                "reason": "Lab reissued the result",
                "actor": "Mona1310S4",
                "event_date": "2027-01-11",
            },
        )

    def test_corrected_figures_carry_to_action_description(self) -> None:
        self.assertIn("measured 62 ug/m3", self.description())
        self.assertIn("124.00% of limit", self.description())

        # 75/50 = 150.00%, still over: figures carry.
        self.correct("75", "50")
        self.assertIn("measured 75 ug/m3", self.description())
        self.assertIn("150.00% of limit", self.description())
        self.assertNotIn("measured 62", self.description())

        # 75/60 = 125.00%, still over: limit carries too.
        self.correct("75", "60")
        self.assertIn("entered limit 60 ug/m3", self.description())
        self.assertIn("125.00% of limit", self.description())

        history = self.sql(
            "SELECT COUNT(*) FROM action_history WHERE event='description corrected'"
        )
        self.assertEqual(history, [(2,)])

        # A deliberately rewritten description is untouched.
        conn = sqlite3.connect(self.db)
        conn.execute("UPDATE actions SET description='Crew wording1310S4'")
        conn.commit()
        conn.close()
        self.correct("90", "60")
        self.assertEqual(self.description(), "Crew wording1310S4")
