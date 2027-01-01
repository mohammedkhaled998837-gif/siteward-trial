"""Mistyped inspection date corrected on equipment/ladder screens.

Hand calculation first (today 2027-01-11): grinder interval 30
days, inspected typed 2027-01-10 pass -> cleared 1, next due
2027-02-09. Correcting the date to 2027-01-06 with the inspector
unchanged stands -> next due 2027-02-05, old -> new named. Blank
date, future 2027-01-12 and identical date+inspector are refused
and change nothing. Ladder, same numbers: due 2027-02-09 ->
2027-02-05 after the same correction on /ladders.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionDateCorrectionTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, body = self.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def test_equipment_inspection_date_corrected(self) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": "GR-2021S1",
                "kind": "grinder",
                "description": "Angle grinder 2021S1",
                "site": "Alpha2021S1",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.post_ok(
            "/equipment/1/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Nadia2021S1",
                "result": "pass",
                "notes": "",
            },
        )
        body = self.get("/equipment")
        self.assertIn("cleared: 1", body)
        self.assertIn("next due: 2027-02-09", body)

        for fields, needle in (
            (
                {
                    "inspector": "Nadia2021S1",
                    "inspection_date": "",
                    "reason": "date typo",
                },
                "inspection_date",
            ),
            (
                {
                    "inspector": "Nadia2021S1",
                    "inspection_date": "2027-01-12",
                    "reason": "date typo",
                },
                "future",
            ),
            (
                {
                    "inspector": "Nadia2021S1",
                    "inspection_date": "2027-01-10",
                    "reason": "date typo",
                },
                "already",
            ),
        ):
            _status, body = self.post(
                "/equipment/inspection/1/correct-inspector", fields
            )
            self.assertIn(needle, body)
            self.assertIn("next due: 2027-02-09", self.get("/equipment"))

        self.post_ok(
            "/equipment/inspection/1/correct-inspector",
            {
                "inspector": "Nadia2021S1",
                "inspection_date": "2027-01-06",
                "reason": "date misread",
            },
        )
        body = self.get("/equipment")
        self.assertIn("next due: 2027-02-05", body)
        self.assertIn("2027-01-10 -&gt; 2027-01-06", body)
        self.assertIn("date misread", body)
        self.assertIn("cleared: 1", body)

    def test_ladder_inspection_date_corrected(self) -> None:
        self.post_ok(
            "/ladders",
            {
                "item_id": "LAD-2021S1",
                "description": "Extension ladder 2021S1",
                "site": "Alpha2021S1",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.post_ok(
            "/ladders/1/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Nadia2021S1",
                "result": "pass",
                "notes": "",
            },
        )
        self.assertIn("next due: 2027-02-09", self.get("/ladders"))
        self.post_ok(
            "/ladders/inspection/1/correct-inspector",
            {
                "inspector": "Nadia2021S1",
                "inspection_date": "2027-01-06",
                "reason": "date misread",
            },
        )
        body = self.get("/ladders")
        self.assertIn("next due: 2027-02-05", body)
        self.assertIn("2027-01-10 -&gt; 2027-01-06", body)
