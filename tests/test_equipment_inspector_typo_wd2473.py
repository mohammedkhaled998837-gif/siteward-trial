"""Equipment inspector name typo corrected from the Equipment screen.

Hand calculation first (today 2027-01-11): one grinder, manager-
entered 30 days, inspected 2027-01-10, pass, so cleared 1 and
next due 2027-01-10 + 30 days = 2027-02-09. Inspector written
Nadja2473, corrected to Nadia2473 with a reason: cleared count,
pass and due date stand, old name and reason named in the
history, and the inspector board counts Nadia2473 only. Blank
name, same name and no reason are refused by name and change
nothing.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentInspectorTypoWd2473Tests(unittest.TestCase):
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
            "/equipment",
            {
                "item_id": "GR-2473",
                "kind": "grinder",
                "description": "Angle grinder 2473",
                "site": "Alpha2473",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/equipment/1/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Nadja2473",
                "result": "pass",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/equipment")
        self.assertIn("cleared: 1", body)
        self.assertIn("next due: 2027-02-09", body)
        self.assertIn("by Nadja2473", body)

        for fields, needle in (
            ({"inspector": "", "reason": "typo"}, "inspector"),
            ({"inspector": "Nadja2473", "reason": "typo"}, "already"),
            ({"inspector": "Nadia2473", "reason": ""}, "reason"),
        ):
            _status, body = self.post(
                "/equipment/inspection/1/correct-inspector", fields
            )
            self.assertIn(needle, body)
            self.assertIn("by Nadja2473", self.get("/equipment"))

        status, _ = self.post(
            "/equipment/inspection/1/correct-inspector",
            {"inspector": "Nadia2473", "reason": "name misspelled"},
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/equipment")
        self.assertIn("by Nadia2473", body)
        self.assertIn("Nadja2473", body)  # old name in correction note
        self.assertIn("name misspelled", body)
        self.assertIn("cleared: 1", body)
        self.assertIn("next due: 2027-02-09", body)
        board = self.get("/inspector-board.csv?asof=2027-01-11")
        self.assertIn("Nadia2473", board)
        self.assertNotIn("Nadja2473", board)
