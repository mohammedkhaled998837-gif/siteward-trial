"""Respelled same inspector correction refused at both doors.

Hand calculation first (today 2027-01-11): grinder GR-56000 every
30 days, inspected 2027-01-10 pass by "Mona 56000", so cleared 1
and next due 2027-01-10 + 30 days = 2027-02-09. Correcting the
inspector to "mona  56000" is the same person respelled: refused
naming Mona 56000, cleared and due stand, no correction history.
Correcting to Nadia56000 is a different person and stands. The
ladder door is the same table: LD-56000 inspected 2027-01-10 by
"Omar 56000", correcting to "omar  56000" refused naming
Omar 56000, correcting to Layla56000 stands.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectorRespelledSameWd56000Tests(unittest.TestCase):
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

    def test_respelled_same_inspector_refused_both_doors(self) -> None:
        status, _ = self.post(
            "/equipment",
            {
                "item_id": "GR-56000",
                "kind": "grinder",
                "description": "Angle grinder 56000",
                "site": "Alpha56000",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/equipment/1/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Mona 56000",
                "result": "pass",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/equipment")
        self.assertIn("cleared: 1", body)
        self.assertIn("next due: 2027-02-09", body)
        self.assertIn("by Mona 56000", body)

        _status, body = self.post(
            "/equipment/inspection/1/correct-inspector",
            {"inspector": "mona  56000", "reason": "respelled56000"},
        )
        self.assertIn("already Mona 56000", body)
        body = self.get("/equipment")
        self.assertIn("by Mona 56000", body)
        self.assertNotIn("respelled56000", body)
        self.assertIn("cleared: 1", body)
        self.assertIn("next due: 2027-02-09", body)

        status, _ = self.post(
            "/equipment/inspection/1/correct-inspector",
            {"inspector": "Nadia56000", "reason": "wrong person56000"},
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/equipment")
        self.assertIn("by Nadia56000", body)
        self.assertIn("Mona 56000", body)

        status, _ = self.post(
            "/ladders",
            {
                "item_id": "LD-56000",
                "description": "Extension ladder 56000",
                "site": "Alpha56000",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/ladders/2/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Omar 56000",
                "result": "pass",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)

        _status, body = self.post(
            "/ladders/inspection/2/correct-inspector",
            {"inspector": "omar  56000", "reason": "respelled56000"},
        )
        self.assertIn("already Omar 56000", body)
        body = self.get("/ladders")
        self.assertIn("Omar 56000", body)
        self.assertNotIn("respelled56000", body)

        status, _ = self.post(
            "/ladders/inspection/2/correct-inspector",
            {"inspector": "Layla56000", "reason": "wrong person56000"},
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertIn("Layla56000", self.get("/ladders"))
