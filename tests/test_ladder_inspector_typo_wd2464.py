"""Ladder inspector name typo corrected from the ladder screen.

Hand calculation first (today 2027-01-11): one live ladder,
inspected 2027-01-10, pass, every 30 days, so cleared 1 of 1
(100.00%) and next due 2027-01-10 + 30 days = 2027-02-09.
Inspector written Nadja2464, corrected to Nadia2464 with a
reason: cleared count, due date and pass stand, old name and
reason named on the screen, CSV carries Nadia2464. Blank name,
same name and no reason are refused by name and change nothing.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderInspectorTypoWd2464Tests(unittest.TestCase):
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

    def test_inspector_typo_corrected_pass_stands(self) -> None:
        status, _ = self.post(
            "/ladders",
            {
                "item_id": "LAD-2464",
                "description": "Extension ladder 2464",
                "site": "Alpha2464",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/ladders/1/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Nadja2464",
                "result": "pass",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/ladders")
        self.assertIn("cleared: 1", body)
        self.assertIn("next due: 2027-02-09", body)
        self.assertIn("by Nadja2464", body)

        for fields, needle in (
            ({"inspector": "", "reason": "typo"}, "inspector"),
            ({"inspector": "Nadja2464", "reason": "typo"}, "already"),
            ({"inspector": "Nadia2464", "reason": ""}, "reason"),
        ):
            _status, body = self.post("/ladders/inspection/1/correct-inspector", fields)
            self.assertIn(needle, body)
            self.assertIn("by Nadja2464", self.get("/ladders"))

        status, _ = self.post(
            "/ladders/inspection/1/correct-inspector",
            {"inspector": "Nadia2464", "reason": "name misspelled"},
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/ladders")
        self.assertIn("by Nadia2464", body)
        self.assertIn("Nadja2464", body)  # old name in correction note
        self.assertIn("name misspelled", body)
        self.assertIn("cleared: 1", body)
        self.assertIn("next due: 2027-02-09", body)
        csv_body = self.get("/ladders.csv")
        self.assertIn("Nadia2464", csv_body)
        self.assertNotIn("Nadja2464", csv_body)
