"""Mistyped exposure sampled date is correctable on its screen.

Hand first, today 2027-01-11, site opened 2026-12-01:
EX-2140S5 measured 62, limit 50 -> 124.00% of limit, over.
Sampled typed 2027-01-09, really 2027-01-06: correcting the
date alone stands, still 124.00%. Blank, invalid, future and
before-opening dates refuse; an identical correction refuses.
EX-2140S5B is identical in every identity field on 2027-01-07,
so correcting A onto that date refuses naming B. Converted due
2027-01-10: correcting sampled to 2027-01-11 refuses naming
the due date; 2027-01-08 stands. Absent field keeps the date.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExposureSampledDateCorrectionMain2140S5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2140S5",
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
        self.add("EX-2140S5", "2027-01-09")
        self.pk = int(
            self.sql("SELECT id FROM exposure_samples WHERE sample_id='EX-2140S5'")[0][
                0
            ]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def add(self, sample_id: str, sampled_date: str) -> None:
        self.post_ok(
            "/exposure",
            {
                "sample_id": sample_id,
                "site_id": "1",
                "agent": "Respirable crystalline silica",
                "task_area": "Cutting bay",
                "sampled_date": sampled_date,
                "sampled_by": "Lab2140S5",
                "worker_or_area": "Saw operator",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )

    def correct(self, sampled_date: str | None) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "measured_value": "62",
            "limit_value": "50",
            "sampled_by": "Lab2140S5",
            "reason": "Lab report date mistyped",
            "actor": "Mona2140S5",
            "event_date": "2027-01-11",
        }
        if sampled_date is not None:
            fields["sampled_date"] = sampled_date
        status, _h, body = self.c.post(f"/exposure/{self.pk}", fields)
        return status, str(body)

    def sampled(self) -> str:
        return str(
            self.sql(
                "SELECT sampled_date FROM exposure_samples WHERE id=?", (self.pk,)
            )[0][0]
        )

    def test_sampled_date_correction(self) -> None:
        # 62/50 = 124.00%; correcting the date alone stands.
        status, _body = self.correct("2027-01-06")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sampled(), "2027-01-06")
        history = self.sql(
            "SELECT detail FROM exposure_history WHERE event='corrected'"
        )
        self.assertIn("2027-01-09 -> 2027-01-06", str(history[-1][0]))

        for bad, needle in (
            ("", "sampled_date is empty"),
            ("2027-02-30", "not a valid"),
            ("2027-01-12", "2027-01-11"),
            ("2026-11-30", "2026-12-01"),
            ("2027-01-06", "nothing was changed"),
        ):
            status, body = self.correct(bad)
            self.assertTrue(status.startswith("400"), (bad, status))
            self.assertIn(needle, body)
            self.assertEqual(self.sampled(), "2027-01-06")

        # Identical standing sample on 2027-01-07 blocks that date.
        self.add("EX-2140S5B", "2027-01-07")
        status, body = self.correct("2027-01-07")
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("EX-2140S5B", body)
        self.assertEqual(self.sampled(), "2027-01-06")

        # Converted action due 2027-01-10: sampled after it refuses.
        self.post_ok(
            f"/exposure/{self.pk}",
            {
                "form": "convert",
                "title": "Wet cutting controls2140S5",
                "owner": "Mona2140S5",
                "due_date": "2027-01-10",
            },
        )
        status, body = self.correct("2027-01-11")
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("2027-01-10", body)
        self.assertEqual(self.sampled(), "2027-01-06")

        status, _body = self.correct("2027-01-08")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sampled(), "2027-01-08")

        # Absent field keeps the recorded date; values still correct.
        self.post_ok(
            f"/exposure/{self.pk}",
            {
                "form": "correct",
                "measured_value": "75",
                "limit_value": "50",
                "sampled_by": "Lab2140S5",
                "reason": "Lab reissued the result",
                "actor": "Mona2140S5",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.sampled(), "2027-01-08")
