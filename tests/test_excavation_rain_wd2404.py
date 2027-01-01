"""Rain hazard excavation named on Today until safe re-inspection.

Hand: today 2027-01-11, EX-2404 safe 2027-01-10, rain hazard
2027-01-11 -> do-not-enter 1 named on Today; EX2 safe today absent;
safe re-inspection clears only EX-2404.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationRain2404Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Rain Site2404",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def add(self, eid: str, loc: str) -> None:
        self.post(
            "/excavations",
            {
                "excavation_id": eid,
                "site_id": "1",
                "location": loc,
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-09",
                "notes": "",
            },
        )

    def inspect(self, pk: int, **over: str) -> None:
        fields = {
            "form": "inspect",
            "inspected_date": "2027-01-11",
            "competent_person": "Dana2404",
            "result": "safe_to_enter",
            "findings": "",
            "precautions": "",
            "notes": "",
        }
        fields.update(over)
        self.post(f"/excavations/{pk}", fields)

    def test_rain_hazard_named_today_until_safe(self) -> None:
        self.add("EX-2404", "North trench2404")
        self.add("EX2-2404", "South trench2404")
        self.inspect(1, inspected_date="2027-01-10")
        self.inspect(2)
        self.inspect(
            1,
            result="hazard_found",
            findings="rainwater in trench, wall slumping",
            precautions="workers removed",
        )
        body = self.get("/excavations")
        self.assertIn("do-not-enter: 1", body)
        today = self.get("/")
        self.assertIn("EX-2404", today)
        self.assertIn("rainwater in trench", today)
        self.assertNotIn("EX2-2404", today)
        # reopen keeps
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("EX-2404", self.get("/"))
        self.inspect(1, precautions="pumped out, wall re-sloped")
        today = self.get("/")
        self.assertNotIn("EX-2404", today)
        self.assertIn("do-not-enter: 0", self.get("/excavations"))
