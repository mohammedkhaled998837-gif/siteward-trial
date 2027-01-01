"""Drill withdraw/restore history (wd9500).

Hand calculation first (today 2027-01-11): DR-9500 held
2027-01-05, cadence 90 days entered, next due 2027-04-05,
evacuation 240 seconds, expected 25, accounted 23, missing 2,
status held. Withdraw 2027-01-10 "entered twice9500" by
Mona9500: withdrawn. Restore 2027-01-11 "register
confirmed9500" by Omar9500: held again, counts and due stand
once, and both events stay named on the detail page and in
CSV correction_note. A second withdraw "wrong site9500" by
Layla9500 leaves it withdrawn with all three events named.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillWithdrawHistoryWd9500Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard9500",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-9500",
                "site_id": "1",
                "drill_date": "2027-01-05",
                "kind": "fire",
                "conducted_by": "Mona9500",
                "scenario": "kitchen fire9500",
                "assembly_point": "Gate B9500",
                "evacuation_seconds": "240",
                "expected_headcount": "25",
                "accounted_headcount": "23",
                "cadence_days": "90",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def act(self, form: str, reason: str, actor: str, event_date: str) -> None:
        self.post_ok(
            "/drills/1",
            {
                "form": form,
                "reason": reason,
                "actor": actor,
                "event_date": event_date,
            },
        )

    def csv_row(self) -> dict[str, str]:
        rows = list(csv.DictReader(io.StringIO(self.get("/drills/1.csv"))))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_withdraw_restore_history_named(self) -> None:
        row = self.csv_row()
        self.assertEqual(row["status"], "held")
        self.assertEqual(row["missing"], "2")
        self.assertEqual(row["next_drill_due"], "2027-04-05")

        self.act("withdraw", "entered twice9500", "Mona9500", "2027-01-10")
        self.assertEqual(self.csv_row()["status"], "withdrawn")

        self.act("restore", "register confirmed9500", "Omar9500", "2027-01-11")
        detail = self.get("/drills/1")
        row = self.csv_row()
        self.assertEqual(row["status"], "held")
        self.assertEqual(row["missing"], "2")
        self.assertEqual(row["next_drill_due"], "2027-04-05")
        for text in (
            "entered twice9500",
            "Mona9500",
            "2027-01-10",
            "register confirmed9500",
            "Omar9500",
            "2027-01-11",
        ):
            self.assertIn(text, detail)
            self.assertIn(text, row["correction_note"])

        self.act("withdraw", "wrong site9500", "Layla9500", "2027-01-11")
        detail = self.get("/drills/1")
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        for text in ("entered twice9500", "register confirmed9500", "wrong site9500"):
            self.assertIn(text, detail)
            self.assertIn(text, row["correction_note"])


if __name__ == "__main__":
    unittest.main()
