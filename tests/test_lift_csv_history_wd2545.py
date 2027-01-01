"""Lift correction history named in CSV export.

Hand calculation first (today 2027-01-11): load 10 t on chart
20 t = 50.00% of chart, planned 2027-01-12, approved by
Danna2545 on 2027-01-10. Operator Omarr2545 corrected to
Omar2545 with a reason, then approver Danna2545 corrected to
Dana2545 with a second reason: both old -> new pairs and both
reasons must stand in the CSV correction_note column, percent
and approval stand. Blank operator and no reason are refused
by name and store nothing.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftCsvHistoryWd2545Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def test_correction_history_named_in_csv(self) -> None:
        status, _ = self.post(
            "/sites",
            {
                "name": "Yard2545",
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
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts",
            {
                "plan_id": "LP-2545",
                "site_id": "1",
                "crane": "TC-2545",
                "load_description": "Beam2545",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omarr2545",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Danna2545",
                "approved_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertIn("50.00% of chart", self.get("/lifts/1"))

        for fields, needle in (
            ({"operator": "", "reason": "typo"}, "operator"),
            ({"operator": "Omar2545", "reason": ""}, "reason"),
        ):
            _status, body = self.post(
                "/lifts/1",
                {
                    "form": "correct_operator",
                    "actor": "Lead2545",
                    "event_date": "2027-01-11",
                    **fields,
                },
            )
            self.assertIn(needle, body)
            self.assertIn("operator Omarr2545", self.get("/lifts/1"))

        status, _ = self.post(
            "/lifts/1",
            {
                "form": "correct_operator",
                "operator": "Omar2545",
                "reason": "operator name misspelled2545",
                "actor": "Lead2545",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "correct_approved_by",
                "approved_by": "Dana2545",
                "reason": "director name misspelled2545",
                "actor": "Lead2545",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)

        body = self.get("/lifts/1")
        self.assertIn("operator Omar2545", body)
        self.assertIn("approved by Dana2545 on 2027-01-10", body)
        self.assertIn("50.00% of chart", body)

        rows = list(csv.DictReader(io.StringIO(self.get("/lifts.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["operator"], "Omar2545")
        self.assertEqual(row["approved_by"], "Dana2545")
        self.assertEqual(row["percent_of_chart"], "50.00")
        note = row["correction_note"]
        self.assertIn("Omarr2545 -> Omar2545", note)
        self.assertIn("operator name misspelled2545", note)
        self.assertIn("Danna2545 -> Dana2545", note)
        self.assertIn("director name misspelled2545", note)
