"""Excavation correction history keeps every correction named.

Hand calculation: today 2027-01-11, EX-2519 opened 2027-01-09,
depth 6.5 ft, shoring, inspected safe 2027-01-09, so today's
inspection is due (2 days) and Today names it. Correcting
location Nroth trench2519 -> North trench2519, then system
detail hydraulic shroes2519 -> hydraulic shores2519, must keep
both old -> new pairs and both reasons on the page and in the
CSV correction_note column; due standing does not move.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationCorrectionHistoryWd2519Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_second_correction_keeps_first_named(self) -> None:
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2519",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-2519",
                "site_id": "1",
                "location": "Nroth trench2519",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shroes2519",
                "opened_date": "2027-01-09",
                "notes": "",
            },
        )
        self.post_ok(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-09",
                "competent_person": "Dana2519",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        self.assertIn("EX-2519", self.get_ok("/"))

        base = {
            "form": "correct",
            "location": "North trench2519",
            "depth_feet": "6.5",
            "protective_system": "shoring",
            "system_detail": "hydraulic shroes2519",
            "actor": "Dina2519",
            "event_date": "2027-01-11",
        }
        _s, _h, resp = self.c.post("/excavations/1", {**base, "reason": ""})
        self.assertIn("reason", resp.lower())
        _s, _h, resp = self.c.post(
            "/excavations/1", {**base, "location": "", "reason": "Sign2519"}
        )
        self.assertIn("location", resp.lower())
        self.assertIn("Nroth trench2519", self.get_ok("/excavations/1"))

        self.post_ok("/excavations/1", {**base, "reason": "Sign spelling2519"})
        self.post_ok(
            "/excavations/1",
            {
                **base,
                "system_detail": "hydraulic shores2519",
                "reason": "Detail spelling2519",
            },
        )
        detail = self.get_ok("/excavations/1")
        self.assertIn("North trench2519", detail)
        self.assertIn("hydraulic shores2519", detail)
        self.assertIn("Nroth trench2519 -&gt; North trench2519", detail)
        self.assertIn("Sign spelling2519", detail)
        self.assertIn("hydraulic shroes2519 -&gt; hydraulic shores2519", detail)
        self.assertIn("Detail spelling2519", detail)
        self.assertIn("EX-2519", self.get_ok("/"))

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/excavations.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["location"], "North trench2519")
        self.assertEqual(rows[0]["system_detail"], "hydraulic shores2519")
        self.assertIn(
            "Nroth trench2519 -> North trench2519", rows[0]["correction_note"]
        )
        self.assertIn("Sign spelling2519", rows[0]["correction_note"])
        self.assertIn(
            "hydraulic shroes2519 -> hydraulic shores2519",
            rows[0]["correction_note"],
        )
        self.assertIn("Detail spelling2519", rows[0]["correction_note"])

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn(
            "Nroth trench2519 -&gt; North trench2519", self.get_ok("/excavations/1")
        )


if __name__ == "__main__":
    unittest.main()
