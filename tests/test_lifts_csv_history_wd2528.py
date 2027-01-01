"""Lift CSV correction history.

Hand calculation first (today 2027-01-11): load 10 t on chart
20 t = 50.00% of chart, threshold 75 so not critical. Plan
approved by Dana2528 on 2027-01-10, planned 2027-01-12.
Operator written Omarr2528; correcting to Omar2528 with a
reason must name old -> new and the reason in /lifts.csv, not
only on the screen, with percent and approval standing. A
second correction keeps the first. Blank operator and no
reason are refused and change nothing.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftsCsvHistoryWd2528Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Yard2528",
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
            "/lifts",
            {
                "plan_id": "LP-2528",
                "site_id": "1",
                "crane": "TC-2528",
                "load_description": "Beam2528",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omarr2528",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.post_ok(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana2528",
                "approved_date": "2027-01-10",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_operator",
            "operator": "Omar2528",
            "reason": "plan spelling2528",
            "actor": "Lead2528",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post("/lifts/1", fields)
        return str(status), str(body)

    def csv_row(self) -> dict[str, str]:
        status, _h, body = self.c.request("GET", "/lifts.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_csv_names_correction_history(self) -> None:
        status, _body = self.correct()
        self.assertTrue(status.startswith(("200", "303")), status)
        row = self.csv_row()
        self.assertEqual(row["operator"], "Omar2528")
        self.assertEqual(row["percent_of_chart"], "50.00")
        self.assertEqual(row["critical"], "no")
        self.assertEqual(row["approved_by"], "Dana2528")
        note = row["correction_note"]
        self.assertIn("Omarr2528", note)
        self.assertIn("Omar2528", note)
        self.assertIn("plan spelling2528", note)
        status, _body = self.correct(operator="Omar Lead2528", reason="full name2528")
        self.assertTrue(status.startswith(("200", "303")), status)
        note = self.csv_row()["correction_note"]
        self.assertIn("Omarr2528", note)
        self.assertIn("full name2528", note)
        for over in ({"operator": ""}, {"reason": ""}):
            _status, body = self.correct(**over)
            self.assertIn("operator Omar Lead2528", self._detail())
            self.assertTrue(body)
        self.assertEqual(self.csv_row()["operator"], "Omar Lead2528")

    def _detail(self) -> str:
        status, _h, body = self.c.request("GET", "/lifts/1")
        self.assertTrue(status.startswith("200"), status)
        return str(body)
