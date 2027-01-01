"""A converted exposure sample cannot be corrected to not over.

Hand calculation first (today 2027-01-11): site Alpha1028Q11 opened
2026-12-01. EX1028Q11-A sampled 2027-01-06, measured 62, entered
limit 50: 62/50 = 124.00% of limit, over; converted due 2027-01-20
(actions 1, open). Correcting measured 62 -> 40 (40/50 = 80.00%,
under) or limit 50 -> 62 (62/62 = 100.00%, at limit, not over) is
refused naming the sample and its action; the sample stays 62/50
and corrected history rows stay 0. Control: measured 62 -> 60
(60/50 = 120.00%, still over) stands, corrected history 1. After
the action is closed, measured 60 -> 40 stands, corrected
history 2. EX1028Q11-B, same 62/50 but never converted, corrects
62 -> 40 and stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExposureCorrectNotOverWatchdog1028Q11Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1028Q11",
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
        for sample_id, area in (
            ("EX1028Q11-A", "Cutting bay"),
            ("EX1028Q11-B", "Mixing bay"),
        ):
            status, _h, body = self.c.post(
                "/exposure",
                {
                    "sample_id": sample_id,
                    "site_id": "1",
                    "agent": "Respirable crystalline silica",
                    "task_area": area,
                    "sampled_date": "2027-01-06",
                    "sampled_by": "Lab1028Q11",
                    "worker_or_area": "Saw operator",
                    "measured_value": "62",
                    "unit": "ug/m3",
                    "limit_value": "50",
                    "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
                    "averaging_period": "8-hour TWA",
                    "notes": "",
                },
            )
            self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def pk(self, sample_id: str) -> int:
        return int(
            self.sql("SELECT id FROM exposure_samples WHERE sample_id=?", (sample_id,))[
                0
            ][0]
        )

    def correct(self, sample_id: str, measured: str, limit: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/exposure/{self.pk(sample_id)}",
            {
                "form": "correct",
                "measured_value": measured,
                "limit_value": limit,
                "sampled_by": "Lab1028Q11",
                "reason": "Lab reissued the result",
                "actor": "Mona1028Q11",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def values(self, sample_id: str) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT measured_value, limit_value FROM exposure_samples "
            "WHERE sample_id=?",
            (sample_id,),
        )

    def corrected_rows(self, sample_id: str) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM exposure_history h "
            "JOIN exposure_samples e ON e.id=h.sample_pk "
            "WHERE e.sample_id=? AND h.event='corrected'",
            (sample_id,),
        )

    def test_correct_to_not_over_refused_while_action_open(self) -> None:
        status, _h, body = self.c.post(
            f"/exposure/{self.pk('EX1028Q11-A')}",
            {
                "form": "convert",
                "title": "Wet cutting controls1028Q11",
                "owner": "Mona1028Q11",
                "due_date": "2027-01-20",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])

        # 40/50 = 80.00% under, and 62/62 = 100.00% at limit:
        # both take the converted sample to not over.
        for measured, limit in (("40", "50"), ("62", "62")):
            status, body = self.correct("EX1028Q11-A", measured, limit)
            self.assertTrue(status.startswith("400"), (status, body[-400:]))
            self.assertIn("EX1028Q11-A", body)
            self.assertIn("Wet cutting controls1028Q11", body)
            self.assertEqual(self.values("EX1028Q11-A"), [("62", "50")])
            self.assertEqual(self.corrected_rows("EX1028Q11-A"), [(0,)])
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])

        # Control: 60/50 = 120.00% is still over, so it stands.
        status, body = self.correct("EX1028Q11-A", "60", "50")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.values("EX1028Q11-A"), [("60", "50")])
        self.assertEqual(self.corrected_rows("EX1028Q11-A"), [(1,)])

        # Close the action; now the correction to under stands.
        action_id = self.sql("SELECT id FROM actions")[0][0]
        status, _h, body = self.c.post(
            f"/actions/{action_id}",
            {
                "form": "close",
                "evidence_note": "Wet cutting in use1028Q11",
                "verified_by": "Omar1028Q11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, body = self.correct("EX1028Q11-A", "40", "50")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.values("EX1028Q11-A"), [("40", "50")])
        self.assertEqual(self.corrected_rows("EX1028Q11-A"), [(2,)])

        # Never converted: correcting to under stands at once.
        status, body = self.correct("EX1028Q11-B", "40", "50")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.values("EX1028Q11-B"), [("40", "50")])
        self.assertEqual(self.corrected_rows("EX1028Q11-B"), [(1,)])


if __name__ == "__main__":
    unittest.main()
